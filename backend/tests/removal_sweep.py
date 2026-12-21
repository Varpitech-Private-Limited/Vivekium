"""One whitespace-normalised source sweep, shared by every removal test.

WHY IT IS SHARED
----------------
The 2026-09-09 feature-removal sweep read one LINE at a time until 2026-09-23, so a
mention wrapped across a newline never matched a pattern containing a space,
and one sat in `workers/tasks.py` for two weeks while every run was green. The
fix was to normalise whitespace first and map offsets back to a line. Every
removal sweep written since needs exactly that, and a second copy of the loop
is how the next one would be written with the blind spot back in it. So the
loop lives here once and each sweep supplies only its patterns, its roots and
its declared exemptions.

WHAT A SWEEP COVERS BY DEFAULT
------------------------------
The places live code and configuration live: the backend's `app/`, `tests/`,
`scripts/` and `harness/`, the frontend's `app/`, `components/` and `lib/`,
`infra/`, the repository `scripts/`, `.github/` and `.env.example`. It skips
`alembic/versions/` (a migration is a dated record of what the schema WAS) and
`docs/history/` (dated provenance), and every exemption beyond those is named
by the calling test with its reason, never inferred by a heuristic.
"""
from __future__ import annotations

import functools
import pathlib
import re
import subprocess
from collections.abc import Iterable

BACKEND = pathlib.Path(__file__).resolve().parents[1]
REPO = BACKEND.parent

#: Text files a sweep reads. Binary artifacts cannot carry a live reference.
SWEPT_SUFFIXES = frozenset(
    {
        ".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".yaml", ".yml",
        ".tf", ".tfvars", ".sh", ".toml", ".cfg", ".ini", ".txt", ".example",
    }
)

DEFAULT_ROOTS: tuple[pathlib.Path, ...] = (
    BACKEND / "app",
    BACKEND / "tests",
    BACKEND / "scripts",
    BACKEND / "harness",
    REPO / "frontend" / "app",
    REPO / "frontend" / "components",
    REPO / "frontend" / "lib",
    REPO / "infra",
    REPO / "scripts",
    REPO / ".github",
    REPO / ".env.example",
)

_NEVER_SWEPT_PARTS = frozenset({"__pycache__", "node_modules", ".terraform", ".next"})

#: Generated data that names test FILES (the removal tests among them), so every
#: sweep whose pattern matches its own file name would hit it. It holds names
#: and seconds, never a live reference.
_NEVER_SWEPT_FILES = frozenset({"backend/tests/shard_durations.json"})


@functools.lru_cache(maxsize=1)
def _repository_names() -> tuple[str, ...]:
    """Tracked files plus untracked files git does NOT ignore, repository-relative.

    A gitignored file is generated output nobody reviews in a diff (an offline
    `terraform plan` dump, a build tree), so a hit in one is not a live
    reference. Asked of git rather than hardcoded, the same rule the impeccable
    gate follows, so the exclusion cannot drift from `.gitignore`. A new file
    that is not yet committed IS swept: it is exactly what a sweep exists to
    catch. There is no fallback when git is unavailable; a sweep that silently
    widened or narrowed its scope would be a blind spot.

    The listing IS the walk: filtering it by root is what keeps forty-odd
    sweeps from each walking and resolving the whole tree (about nine seconds
    a sweep on Windows before 2026-12-21).
    """
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPO,
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    return tuple(sorted(name for name in listed.split("\0") if name))


@functools.lru_cache(maxsize=1)
def _repository_files() -> frozenset[pathlib.Path]:
    """The same listing as resolved paths, for a test that asks of one file."""
    return frozenset((REPO / name).resolve() for name in _repository_names())


@functools.lru_cache(maxsize=64)
def _files_under(roots: tuple[pathlib.Path, ...]) -> tuple[pathlib.Path, ...]:
    found: list[pathlib.Path] = []
    for root in roots:
        if root.is_file():
            found.append(root)
            continue
        if not root.exists():
            continue
        prefix = root.relative_to(REPO).as_posix() + "/"
        for name in _repository_names():
            if not name.startswith(prefix) or pathlib.PurePosixPath(name).suffix not in SWEPT_SUFFIXES:
                continue
            if name in _NEVER_SWEPT_FILES:
                continue
            parts = set(name.split("/"))
            if _NEVER_SWEPT_PARTS & parts:
                continue
            if {"alembic", "versions"} <= parts or {"docs", "history"} <= parts:
                continue
            path = REPO / name
            # A tracked file deleted in the working tree is listed but absent.
            if path.is_file():
                found.append(path)
    return tuple(found)


def _files(roots: Iterable[pathlib.Path]) -> tuple[pathlib.Path, ...]:
    return _files_under(tuple(roots))


def normalised(text: str) -> tuple[str, list[int]]:
    """Collapse every whitespace run to one space; keep a map back to offsets."""
    flat: list[str] = []
    offsets: list[int] = []
    for index, character in enumerate(text):
        if character.isspace():
            if flat and flat[-1] == " ":
                continue
            flat.append(" ")
        else:
            flat.append(character)
        offsets.append(index)
    return "".join(flat), offsets


_WHITESPACE_RUN = re.compile(r"\s+")


def matches(pattern: re.Pattern[str], text: str) -> list[tuple[int, str]]:
    """Every `(line, match)` for `pattern` in `text` with whitespace normalised.

    The flat text comes from one C-level substitution (the regex whitespace class and
    `str.isspace` agree on what whitespace is); the character-by-character
    offset map in `normalised` is built only for a text that has a hit, which
    is almost none of them. Same answer as matching `normalised(text)[0]`.
    """
    flat = _WHITESPACE_RUN.sub(" ", text)
    found = list(pattern.finditer(flat))
    if not found:
        return []
    _, offsets = normalised(text)
    return [(text.count("\n", 0, offsets[m.start()]) + 1, m.group(0)) for m in found]


@functools.lru_cache(maxsize=None)
def _text(path: pathlib.Path) -> str:
    # No decode fallback: a swept text file that is not UTF-8 is a file
    # this sweep cannot vouch for, and skipping it would be a blind spot.
    return path.read_text(encoding="utf-8")


def sweep(
    pattern: re.Pattern[str],
    *,
    exempt: Iterable[pathlib.Path] = (),
    roots: Iterable[pathlib.Path] = DEFAULT_ROOTS,
) -> list[str]:
    """Every `path:line: match` for `pattern` in the swept tree.

    `exempt` is a set of FILES or DIRECTORIES the calling test names with a
    reason beside each. A directory exempts everything under it.

    File contents are cached for the process: a sweep runs against the tree as
    it was when the session first read each file, which is the tree under test.
    """
    exempt_paths = [p.resolve() for p in exempt]
    hits: list[str] = []
    for path in _files(roots):
        if exempt_paths and any(path == e or e in path.parents for e in exempt_paths):
            continue
        for line, match in matches(pattern, _text(path)):
            hits.append(f"{path.relative_to(REPO)}:{line}: {match}")
    return hits
