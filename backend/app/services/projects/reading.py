"""Reading an uploaded file in a process that can be stopped: a project's files,
a resume, a KPI file.

A thread cannot be stopped, so a file built to be slow used to keep the worker
busy after its time was up. Here one child process reads the files of a project
one after another, and a file that takes too long costs the child: it is killed
and the next file gets a new one.

The child is handed no credential and no setting of this service, and what comes
back is JSON, so a reader that is tricked by a file into a wrong answer cannot
run anything here. This is not a sandbox: see `child_environment`. It talks over plain pipes: AWS Lambda has no
/dev/shm, so the queues and pools of `multiprocessing` do not work there.

`Reader` reads the files of a project. `read_document` reads one PDF or Word
file, and raises `DocumentRefused` with a sentence for the person who sent it.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
import warnings
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.services import document_text
from app.services.projects.archive_safety import ArchiveRejected
from app.services.projects.limits import ProjectLimits
from app.services.projects.parsers import Finding, ParsedArtifact, Unreadable, not_read, parse_file

logger = logging.getLogger(__name__)

TOO_SLOW = "This file took too long to read, so it was left out."
STOPPED = "The file could not be read. It may be damaged or protected."

#: How long one PDF or Word file may take, the start of the process included.
DOCUMENT_SECONDS = 20.0
_TRY_ANOTHER = "Save it again as a PDF or Word (.docx) file and upload the new copy."
_TRY_AGAIN = (
    "This file could not be read just now. Please try again in a few minutes. If that does not "
    "help, save it again as a PDF or Word (.docx) file and upload the new copy."
)
#: Why there was no time or no process to read the file. Says nothing about it.
TEMPORARY = {"slow", "stopped"}
REFUSED = {
    "slow": _TRY_AGAIN,
    "stopped": _TRY_AGAIN,
    #: The verdict of a caller that counted the temporary refusals of one file.
    "gave_up": f"This file could not be read after several tries. {_TRY_ANOTHER}",
    "unsafe": f"This file could not be opened safely, so it was not accepted. {_TRY_ANOTHER}",
    "unreadable": f"This file could not be read. It may be damaged or protected by a password. {_TRY_ANOTHER}",
}

#: The longest answer taken from the child: the text of a document and its
#: checked copy, each character at its longest in JSON.
MAX_ANSWER_BYTES = 32 * 1024 * 1024

#: Address space of the child. The worker has 1024 MB for all of it: about 190
#: for itself, 200 for the files of a project (`project_max_extracted_bytes`),
#: 60 for one file and its answer on the way, and this.
CHILD_BYTES = 400 * 1024 * 1024

#: What a Python process needs to start. Nothing else of the environment.
_PASSED_ON = ("PATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR")


def child_environment() -> dict[str, str]:
    """The variables a child is started with: no credential and no setting.

    That is all it holds back. The child runs as the same user, with the same
    disk and an open network, and on Linux it could read this process's own
    environment in /proc. It keeps a secret out of the reach of a mistake, not
    out of the reach of a file that takes over the parser.
    """
    kept = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    return {**kept, "PYTHONPATH": os.pathsep.join(path for path in sys.path if path)}


class DocumentRefused(RuntimeError):
    """The message is written for the person who uploaded the file. A
    `temporary` one is no verdict on the file: the same file may be read next time."""

    def __init__(self, reason: str) -> None:
        super().__init__(REFUSED[reason])
        self.reason = reason
        self.temporary = reason in TEMPORARY


class Reader:
    """Reads files one at a time in a child process, started when needed. No
    document is read past `deadline`, a value of `time.monotonic()`."""

    def __init__(self, limits: ProjectLimits | None = None, deadline: float = float("inf")) -> None:
        self._limits = limits
        self._deadline = deadline
        self._child: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> "Reader":
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop()

    def _start(self) -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            [sys.executable, "-m", "app.services.projects.reading"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            env=child_environment(), cwd=Path(__file__).resolve().parents[3],
        )

    def _stop(self) -> None:
        child, self._child = self._child, None
        if child is None:
            return
        child.kill()
        child.wait()
        for pipe in (child.stdin, child.stdout):
            try:
                pipe.close()
            except OSError:  # unsent bytes for a process that is gone
                logger.debug("project_reader.pipe_already_closed")

    def read(self, path: str, data: bytes, seconds: float) -> ParsedArtifact:
        """One file of a project, or the record of why it was not read."""
        row, why = self._ask({"path": path, "limits": asdict(self._limits)}, data, seconds)
        if row is None:
            return not_read(path, len(data), TOO_SLOW if why == "slow" else STOPPED)
        row["findings"] = [Finding(**finding) for finding in row["findings"]]
        return ParsedArtifact(**row)

    def document(self, part: str, data: bytes, filename: str) -> Any:
        """One part (`document_text.PARTS`) of a PDF or Word file."""
        seconds = min(DOCUMENT_SECONDS, max(self._deadline - time.monotonic(), 0))
        answer, why = self._ask({"path": filename, "part": part}, data, seconds)
        if refused := why if answer is None else answer["refused"]:
            raise DocumentRefused(refused)
        return answer["found"]

    def _ask(self, header: dict[str, Any], data: bytes, seconds: float) -> tuple[dict[str, Any] | None, str]:
        """(the child's answer, or why there is none). Never longer than
        `seconds`, whatever the file does."""
        child = self._child = self._child or self._start()
        expired = threading.Event()

        def expire() -> None:
            expired.set()
            child.kill()

        timer = threading.Timer(seconds, expire)
        timer.start()
        try:
            child.stdin.write(json.dumps({**header, "size": len(data)}).encode() + b"\n" + data)
            child.stdin.flush()
            answer = child.stdout.readline(MAX_ANSWER_BYTES)
        except OSError:
            answer = b""  # the child is gone; which way is decided below
        finally:
            timer.cancel()
            timer.join()
        if expired.is_set() or not answer.endswith(b"\n"):
            self._stop()
        if answer.endswith(b"\n"):
            return json.loads(answer), ""
        # An answer without end comes from the file; the other two do not.
        why = "slow" if expired.is_set() else "unreadable" if len(answer) >= MAX_ANSWER_BYTES else "stopped"
        logger.warning("project_reader.no_answer why=%s bytes=%d", why, len(data))
        return None, why


def read_document(data: bytes, filename: str | None, part: str = "text") -> Any:
    """One uploaded PDF or Word file, read in its own process. Blocks, so an
    async caller runs it in a thread. Raises `DocumentRefused`."""
    with Reader() as reader:
        return reader.document(part, data, filename or "")


def _read_part(part: str, data: bytes, filename: str) -> dict[str, Any]:
    try:
        return {"refused": None, "found": document_text.PARTS[part](data, filename)}
    except (Unreadable, ArchiveRejected) as exc:
        logger.warning("document_reader.refused part=%s reason=%s", part, exc)
        return {"refused": "unsafe"}
    except (ImportError, OSError) as exc:  # this process, not the file
        logger.warning("document_reader.failed part=%s error=%s", part, type(exc).__name__)
        return {"refused": "stopped"}
    except Exception as exc:  # noqa: BLE001 -- a damaged file is an answer, not a crash
        logger.warning("document_reader.unreadable part=%s error=%s", part, type(exc).__name__)
        return {"refused": "unreadable"}


def _limit_memory() -> None:
    if sys.platform != "win32":  # the worker is Linux; a developer's machine has no such limit
        import resource  # noqa: PLC0415

        resource.setrlimit(resource.RLIMIT_AS, (CHILD_BYTES, CHILD_BYTES))


def _only_our_own_log() -> None:
    """A parser library quotes the file in its warnings, line breaks included.
    Only this service's messages, which never do, reach the log."""
    logging.getLogger().setLevel(logging.CRITICAL + 1)
    for ours in ("app", __name__):
        logging.getLogger(ours).setLevel(logging.WARNING)
    warnings.simplefilter("ignore")


def main() -> None:
    """The child: one header line and one file in, one line of JSON out."""
    _limit_memory()
    _only_our_own_log()
    answers = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    # Whatever a library prints goes to the log and never into an answer.
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    while line := sys.stdin.buffer.readline():
        header = json.loads(line)
        data = sys.stdin.buffer.read(header["size"])
        if "part" in header:
            answer = _read_part(header["part"], data, header["path"])
        else:
            answer = asdict(parse_file(header["path"], data, ProjectLimits(**header["limits"])))
        answers.write(json.dumps(answer).encode() + b"\n")
        answers.flush()


if __name__ == "__main__":
    main()
