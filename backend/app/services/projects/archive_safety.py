"""ZIP inspection BEFORE extraction. Candidate archives are hostile until
proven boring.

Every guard runs against the archive's DIRECTORY (ZipInfo) first, so a
decompression bomb is refused before a byte inflates. Extraction then checks
the actual sizes while reading, because a crafted directory can lie.

Two outcomes, never confused:

* A REFUSAL (`ArchiveRejected`) for something only an attack or a broken file
  carries: a path that escapes, a symbolic link, an encrypted member, an
  implausible compression ratio, more files or bytes than the limits. The whole
  archive goes, because one crafted entry says what the archive is for.
* A SKIP, recorded with its reason, for something an honest project contains: a
  file in a format nobody reads, one file over the size limit, a dependency
  folder. The rest of the project is read.

A repository archive comes from GitHub, not from the candidate's computer, and
honest repositories hold symbolic links and more files than the limits, so
there both are skipped and recorded instead (`from_repository=True`).
"""
from __future__ import annotations

import io
import stat
import struct
import zipfile
import zlib
from dataclasses import dataclass, field

from app.services.projects.formats import (
    FAMILY_ARCHIVE,
    classify,
    is_ignored_path,
    reading_order,
)
from app.services.projects.limits import ProjectLimits

#: Bytes of directory allowed per permitted entry. The directory is what the
#: ZIP library loads into memory before any check here can run, so its size is
#: read from the trailer first. Generous, because dependency folders are listed
#: in it and then ignored.
_DIRECTORY_BYTES_PER_ENTRY = 4096
#: Files listed as skipped, per archive. The record says when there were more.
MAX_SKIPPED_LISTED = 200
#: What one office file (itself a ZIP of XML) may inflate to in memory.
OFFICE_MAX_XML_BYTES = 24 * 1024 * 1024
OFFICE_MAX_TOTAL_BYTES = 64 * 1024 * 1024
OFFICE_MAX_MEMBERS = 5000

SKIP_LINK = "This is a link to another place, so it was not followed."
SKIP_TOO_LARGE = "This file is over the size limit for one file, so it was not read."
SKIP_OVER_LIMIT = "The project holds more files than are read; this one was left out."


class ArchiveRejected(RuntimeError):
    """The archive failed a security check. `reason` is candidate-safe."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ExtractedFile:
    """One safely extracted member: its path inside the archive and bytes."""

    path: str
    data: bytes


@dataclass(frozen=True)
class SkippedFile:
    path: str
    size: int
    reason: str


@dataclass
class Extraction:
    files: list[ExtractedFile] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)

    def skip(self, path: str, size: int, reason: str) -> None:
        if len(self.skipped) < MAX_SKIPPED_LISTED:
            self.skipped.append(SkippedFile(path, size, reason))


@dataclass
class Budget:
    """Spent across EVERY archive and nesting level of one submission, so
    nested archives share one limit instead of each receiving their own."""

    bytes_read: int = 0
    files: int = 0


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    # The Unix mode lives in the high 16 bits of external_attr.
    return stat.S_ISLNK(info.external_attr >> 16)


def _is_traversal(name: str) -> bool:
    if any(ord(char) < 32 for char in name):
        # A NUL or control character in a name truncates or rewrites the path
        # on the filesystem that eventually sees it.
        return True
    normalised = name.replace("\\", "/")
    if normalised.startswith(("/", "~")):
        return True
    # A drive letter ("C:") is absolute on the platform that wrote it.
    if len(normalised) > 1 and normalised[1] == ":":
        return True
    return any(segment == ".." for segment in normalised.split("/"))


def _open(data: bytes, max_directory_bytes: int) -> zipfile.ZipFile:
    trailer = data.rfind(b"PK\x05\x06", max(0, len(data) - 65_557))
    if trailer >= 0 and len(data) >= trailer + 22:
        (directory_bytes,) = struct.unpack("<L", data[trailer + 12 : trailer + 16])
        if directory_bytes > max_directory_bytes:
            raise ArchiveRejected("The archive contains more entries than the processing limit.")
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError) as exc:
        raise ArchiveRejected("The archive could not be read as a ZIP file.") from exc


def _read(archive: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    try:
        with archive.open(info) as handle:
            # +1 so a member lying about its size is detected, not truncated
            # silently into plausible-looking evidence.
            payload = handle.read(limit + 1)
    except (
        zipfile.BadZipFile, zlib.error, NotImplementedError, RuntimeError, OSError, EOFError,
        ValueError,
    ) as exc:
        raise ArchiveRejected(
            "The archive contains an entry that could not be read safely."
        ) from exc
    if len(payload) > limit:
        raise ArchiveRejected("The archive contains an entry larger than the per-file limit.")
    return payload


def _inspect(
    archive: zipfile.ZipFile, limits: ProjectLimits, found: Extraction, *, from_repository: bool
) -> list[tuple[str, zipfile.ZipInfo]]:
    """(path, member) for every member worth reading, most telling first."""
    file_limit = limits.repo_max_file_bytes if from_repository else limits.max_file_bytes
    kept: list[tuple[str, zipfile.ZipInfo]] = []
    entries = 0
    for info in archive.infolist():
        if info.is_dir():
            continue
        if _is_traversal(info.filename):
            raise ArchiveRejected("The archive contains an entry whose path escapes the archive.")
        path = info.filename.replace("\\", "/")
        if from_repository:
            path = path.partition("/")[2]  # GitHub puts everything in one folder
        if not path or is_ignored_path(path):
            continue
        entries += 1
        if entries > limits.max_archive_entries and not from_repository:
            raise ArchiveRejected(
                "The archive contains more entries than the processing limit "
                f"({limits.max_archive_entries})."
            )
        if _is_symlink(info):
            if not from_repository:
                raise ArchiveRejected("The archive contains a symbolic link entry.")
            found.skip(path, 0, SKIP_LINK)
            continue
        if info.flag_bits & 0x1:
            raise ArchiveRejected(
                "The archive contains an encrypted entry. Remove the password and upload it again."
            )
        cls = classify(path)
        if not cls.supported or (from_repository and cls.family == FAMILY_ARCHIVE):
            found.skip(path, info.file_size, cls.limitation or "ZIP files inside a repository are not opened.")
            continue
        if info.file_size > 1024 * 1024 and (
            info.file_size > limits.max_compression_ratio * max(info.compress_size, 1)
        ):
            raise ArchiveRejected(
                "The archive contains an entry with an implausible compression ratio."
            )
        if info.file_size > file_limit:
            found.skip(path, info.file_size, SKIP_TOO_LARGE)
            continue
        kept.append((path, info))
    kept.sort(key=lambda item: reading_order(item[0]))
    if from_repository:
        for path, info in kept[limits.repo_max_files :]:
            found.skip(path, info.file_size, SKIP_OVER_LIMIT)
        kept = kept[: limits.repo_max_files]
    if sum(info.file_size for _, info in kept) > limits.max_extracted_bytes:
        raise ArchiveRejected("The archive declares more content than the extraction limit.")
    return kept


def extract(
    data: bytes, limits: ProjectLimits, *,
    depth: int = 0, budget: Budget | None = None, from_repository: bool = False,
) -> Extraction:
    """Read an archive under every limit, opening ZIPs inside it up to the depth
    limit. Raises `ArchiveRejected`; an ordinary unread file is in `skipped`."""
    if depth > limits.max_archive_depth:
        raise ArchiveRejected("The archive nests other archives deeper than the processing limit.")
    budget = budget or Budget()
    found = Extraction()
    entries = 50_000 if from_repository else limits.max_archive_entries
    with _open(data, entries * _DIRECTORY_BYTES_PER_ENTRY) as archive:
        for path, info in _inspect(archive, limits, found, from_repository=from_repository):
            payload = _read(archive, info, limits.max_file_bytes)
            budget.bytes_read += len(payload)
            if budget.bytes_read > limits.max_extracted_bytes:
                raise ArchiveRejected("The archive inflates past the total extraction limit.")
            if classify(path).family == FAMILY_ARCHIVE:
                inner = extract(payload, limits, depth=depth + 1, budget=budget)
                found.files.extend(ExtractedFile(f"{path}/{f.path}", f.data) for f in inner.files)
                for item in inner.skipped:
                    found.skip(f"{path}/{item.path}", item.size, item.reason)
                continue
            budget.files += 1
            if budget.files > limits.max_archive_entries:
                raise ArchiveRejected("The archive expands to more files than the processing limit.")
            found.files.append(ExtractedFile(path, payload))
    return found


def open_office_file(data: bytes) -> zipfile.ZipFile:
    """An office file (a ZIP of XML) that is safe to inflate in memory.

    The declared sizes are the bound: `zipfile` never returns more than a
    member declares, so a member that lies is cut and fails its checksum.
    """
    archive = _open(data, OFFICE_MAX_MEMBERS * 256)
    members = archive.infolist()
    xml = sum(m.file_size for m in members if m.filename.lower().endswith((".xml", ".rels")))
    if (
        len(members) > OFFICE_MAX_MEMBERS
        or xml > OFFICE_MAX_XML_BYTES
        or sum(m.file_size for m in members) > OFFICE_MAX_TOTAL_BYTES
    ):
        raise ArchiveRejected("This office file unpacks to more than the size limit, so it was not read.")
    return archive
