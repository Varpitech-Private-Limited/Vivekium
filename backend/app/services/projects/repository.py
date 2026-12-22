"""Public-repository reading. Public only: no OAuth, no token from a candidate,
so no private access path exists to widen. A private repository gets a plain
answer: upload it as a ZIP.

HOW IT IS READ. One request downloads the repository as GitHub's own ZIP of the
default branch, whose comment is the exact commit, and that archive goes
through `archive_safety` like any other. Until 2026-12-23 each file was one
call to the REST API, which allows sixty an hour: a read of `pallets/flask` got
sixteen files and lost twenty four, none of them source code, and was recorded
as a success. Nothing from a repository is ever run, built or installed.

The REST API is asked two things only, both optional: whether the repository is
a copy of another one, and who the public commit history names. When it does
not answer, the files are still read in full and the record says the history
was not available.

EVERY OUTBOUND REQUEST GOES THROUGH `services/egress` (W9.3). This module
fetches from a CANDIDATE SUPPLIED URL, from a task that also holds tenant data.
`validate_repository_url` checks the string once, before a redirect chain it
never sees; `egress` re-applies the host allowlist on every hop, refuses an
address that is not public, and bounds the read.

`SUPPORTED_HOSTS` AND `egress.ALLOWED_HOSTS` ARE DIFFERENT LISTS and stay so:
the first is where a candidate's link may point, the second is where this
service may connect.
"""
from __future__ import annotations

import asyncio
import io
import logging
import re
import zipfile
from dataclasses import dataclass
from urllib.parse import quote, urlparse

import httpx

from app.core.config import get_settings
from app.services import egress
from app.services.projects import archive_safety
from app.services.projects.limits import ProjectLimits

logger = logging.getLogger(__name__)

#: The largest repository archive read. Above it the candidate is asked for a
#: ZIP of the parts that matter.
ARCHIVE_LIMITS = egress.EgressLimits(
    max_response_bytes=60 * 1024 * 1024,
    max_redirects=3,
    connect_timeout_seconds=5.0,
    read_timeout_seconds=25.0,
)
#: The whole download, so a slow host cannot spend the worker's two minutes.
ARCHIVE_SECONDS = 45.0

NOT_PUBLIC = (
    "This repository is private, empty, or the link is wrong. Only public "
    "repositories can be read. If yours is private, download it from GitHub as "
    "a ZIP file and upload that instead."
)
TOO_LARGE = (
    "This repository is too large to read from its link. Upload a ZIP file with "
    "the parts that show your work."
)


class RepositoryRejected(RuntimeError):
    """The URL is not an acceptable public repository. Candidate-safe reason."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class RepositoryUnavailable(RuntimeError):
    """The provider could not serve the repository right now. Retryable."""


@dataclass(frozen=True)
class RepositoryRef:
    provider: str
    host: str
    owner: str
    name: str
    url: str


@dataclass
class RepositoryFetch:
    ref: RepositoryRef
    #: The exact commit the files are from.
    commit_sha: str
    contents: archive_safety.Extraction
    #: True when GitHub says it is a copy, None when it did not say.
    is_fork: bool | None = None
    #: (name, email) of each commit author in the recent public history, newest
    #: first, or None when GitHub did not give it. Compared with the candidate
    #: and then dropped: other people's names are never stored.
    authors: list[tuple[str, str]] | None = None


#: host -> provider key.
SUPPORTED_HOSTS: dict[str, str] = {
    "github.com": "github",
    "www.github.com": "github",
}


_OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_SHA = re.compile(r"[0-9a-f]{40}")


def validate_repository_url(url: str) -> RepositoryRef:
    """Accept exactly `https://<supported host>/<owner>/<repo>`.

    Credentials embedded in the URL are refused outright: this pipeline
    handles public repositories only, and a URL carrying a token is a secret
    the candidate should never have been asked for.
    """
    raw = (url or "").strip()
    if not raw:
        raise RepositoryRejected("No repository URL was provided.")
    parsed = urlparse(raw)
    if parsed.scheme != "https":
        raise RepositoryRejected("Repository links must start with https.")
    if parsed.username or parsed.password:
        raise RepositoryRejected(
            "Repository links must not contain credentials. Only public "
            "repositories are supported."
        )
    host = (parsed.hostname or "").lower()
    provider = SUPPORTED_HOSTS.get(host)
    if provider is None:
        supported = ", ".join(sorted(set(SUPPORTED_HOSTS) - {"www.github.com"}))
        raise RepositoryRejected(
            f"That repository host is not supported yet. Supported: {supported}."
        )
    segments = [s for s in (parsed.path or "").split("/") if s]
    if len(segments) < 2:
        raise RepositoryRejected(
            "The link must point at a repository, for example "
            "https://github.com/owner/project."
        )
    owner, name = segments[0], segments[1]
    if name.endswith(".git"):
        name = name[:-4]
    if not owner or not name:
        raise RepositoryRejected("The repository owner or name is missing.")
    # Both segments are spliced into API paths, so only the characters GitHub
    # itself allows in an owner or repository name get through.
    if not _OWNER.fullmatch(owner) or not _NAME.fullmatch(name) or not name.strip("."):
        raise RepositoryRejected("The repository owner or name is not valid.")
    return RepositoryRef(
        provider=provider,
        host="github.com" if provider == "github" else host,
        owner=owner,
        name=name,
        url=f"https://{host}/{owner}/{name}",
    )


# ── GitHub ───────────────────────────────────────────────────────────────────


def _repo_path(ref: RepositoryRef) -> str:
    return f"{quote(ref.owner, safe='')}/{quote(ref.name, safe='')}"


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Vivekium-ProjectReader",
    }
    token = (get_settings().github_api_token or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def _history(ref: RepositoryRef, commit_sha: str) -> tuple[bool | None, list[tuple[str, str]] | None]:
    """(is a copy, commit authors) from the REST API, or None for what it did
    not give. The files are already read, so this never fails the project."""
    base = f"https://api.github.com/repos/{_repo_path(ref)}"
    is_fork: bool | None = None
    authors: list[tuple[str, str]] | None = None
    try:
        async with egress.build_client(headers=_github_headers()) as client:
            about = await egress.get(client, base)
            if about.status_code == 200:
                is_fork = bool(about.json().get("fork"))
            commits = await egress.get(client, f"{base}/commits?sha={commit_sha}&per_page=100")
            if commits.status_code == 200:
                authors = [
                    (str(author.get("name") or ""), str(author.get("email") or ""))
                    for row in commits.json()
                    if (author := (row.get("commit") or {}).get("author"))
                ]
    except (egress.EgressRefused, httpx.HTTPError, ValueError, AttributeError) as exc:
        logger.warning("project_reader.history_unavailable error=%s", type(exc).__name__)
    if authors is None:
        logger.warning("project_reader.history_not_given")
    return is_fork, authors


async def _download(ref: RepositoryRef) -> bytes:
    # No token here: the archive host is public and is given no credential.
    async with egress.build_client(
        headers={"User-Agent": "Vivekium-ProjectReader"}, limits=ARCHIVE_LIMITS
    ) as client:
        response = await egress.get(
            client, f"https://codeload.github.com/{_repo_path(ref)}/zip/HEAD", limits=ARCHIVE_LIMITS
        )
    if response.status_code == 404:
        raise RepositoryRejected(NOT_PUBLIC)
    if response.status_code != 200:
        raise RepositoryUnavailable(f"github answered {response.status_code}")
    return response.content


async def fetch_repository(ref: RepositoryRef, limits: ProjectLimits) -> RepositoryFetch:
    """The repository's files at one exact commit, plus its public history.

    `RepositoryRejected` will not change by waiting; `RepositoryUnavailable`
    may, and the task's retry owns that wait. There is no partial success: a
    download that did not finish is an outage, never a small project.
    """
    try:
        async with asyncio.timeout(ARCHIVE_SECONDS):
            data = await _download(ref)
    except egress.ResponseTooLarge as exc:
        raise RepositoryRejected(TOO_LARGE) from exc
    except egress.EgressRefused as exc:
        # TERMINAL: waiting will not make an off-allowlist host or a link-local
        # address acceptable, and retrying would repeat an attack on a schedule.
        raise RepositoryRejected("The repository link could not be opened safely.") from exc
    except (httpx.HTTPError, TimeoutError) as exc:
        raise RepositoryUnavailable(f"repository fetch failed: {type(exc).__name__}") from exc
    contents = await asyncio.to_thread(
        archive_safety.extract, data, limits, from_repository=True
    )
    commit_sha = archive_comment(data)
    is_fork, authors = await _history(ref, commit_sha)
    return RepositoryFetch(
        ref=ref, commit_sha=commit_sha, contents=contents, is_fork=is_fork, authors=authors
    )


def archive_comment(data: bytes) -> str:
    """The commit GitHub built the archive from, which it writes as the ZIP's
    comment. Without it the record could not say what was read."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        comment = archive.comment.decode("ascii", errors="replace").strip()
    if not _SHA.fullmatch(comment):
        raise RepositoryUnavailable("the repository archive named no commit")
    return comment
