"""Reading a project's files in a process that can be stopped.

A thread cannot be stopped, so a file built to be slow used to keep the worker
busy after its time was up. Here one child process reads the files of a project
one after another, and a file that takes too long costs the child: it is killed
and the next file gets a new one.

The child is given no credential and no setting of this service, and what comes
back is JSON, so a reader that is tricked by a file can say something wrong but
cannot run anything here. It talks over plain pipes: AWS Lambda has no
/dev/shm, so the queues and pools of `multiprocessing` do not work there.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.services.projects.limits import ProjectLimits
from app.services.projects.parsers import Finding, ParsedArtifact, not_read, parse_file

logger = logging.getLogger(__name__)

TOO_SLOW = "This file took too long to read, so it was left out."
STOPPED = "The file could not be read. It may be damaged or protected."

#: Address space of the child: room for the largest office file, and less than
#: the worker has, so a file that unpacks without end fails in the child.
CHILD_BYTES = 640 * 1024 * 1024

#: What a Python process needs to start. Nothing else of the environment.
_PASSED_ON = ("PATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR")


def child_environment() -> dict[str, str]:
    kept = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    return {**kept, "PYTHONPATH": os.pathsep.join(path for path in sys.path if path)}


class Reader:
    """Reads files one at a time in a child process, started when needed."""

    def __init__(self, limits: ProjectLimits) -> None:
        self._limits = limits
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
        """One file, or the record of why it was not read. Never longer than
        `seconds`, whatever the file does."""
        child = self._child = self._child or self._start()
        expired = threading.Event()

        def expire() -> None:
            expired.set()
            child.kill()

        timer = threading.Timer(seconds, expire)
        timer.start()
        try:
            header = {"path": path, "size": len(data), "limits": asdict(self._limits)}
            child.stdin.write(json.dumps(header).encode() + b"\n" + data)
            child.stdin.flush()
            answer = child.stdout.readline()
        except OSError:
            answer = b""  # the child is gone; which way is decided below
        finally:
            timer.cancel()
            timer.join()
        if expired.is_set() or not answer.endswith(b"\n"):
            self._stop()
            logger.warning(
                "project_reader.%s bytes=%d", "file_too_slow" if expired.is_set() else "child_died", len(data)
            )
        if answer.endswith(b"\n"):
            row: dict[str, Any] = json.loads(answer)
            row["findings"] = [Finding(**finding) for finding in row["findings"]]
            return ParsedArtifact(**row)
        return not_read(path, len(data), TOO_SLOW if expired.is_set() else STOPPED)


def _limit_memory() -> None:
    if sys.platform != "win32":  # the worker is Linux; a developer's machine has no such limit
        import resource  # noqa: PLC0415

        resource.setrlimit(resource.RLIMIT_AS, (CHILD_BYTES, CHILD_BYTES))


def main() -> None:
    """The child: one header line and one file in, one line of JSON out."""
    _limit_memory()
    answers = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    # Whatever a library prints goes to the log and never into an answer.
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    while line := sys.stdin.buffer.readline():
        header = json.loads(line)
        data = sys.stdin.buffer.read(header["size"])
        artifact = parse_file(header["path"], data, ProjectLimits(**header["limits"]))
        answers.write(json.dumps(asdict(artifact)).encode() + b"\n")
        answers.flush()


if __name__ == "__main__":
    main()
