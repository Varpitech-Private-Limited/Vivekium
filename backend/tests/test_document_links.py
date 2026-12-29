"""Documents open without a token in the address (owner 2026-12-30).

A hiring team opens a candidate's resume in a new tab. The tab loads the
same-origin API route through the Next.js proxy, and the session cookie is the
only credential: the route answers the file itself, never a redirect to an
address carrying an access token. The tenant and capability checks are the
DB-backed tests in `test_http_tenant_isolation.py` and `test_job_access.py`.
"""
from __future__ import annotations

import re
import uuid
from types import SimpleNamespace

import pytest

from app.api import candidates as candidates_api
from app.main import app
from app.models.enums import Role
from tests.job_access_doubles import reach_every_job
from tests.removal_sweep import REPO, sweep


class _Result:
    def __init__(self, rows: list):
        self._rows = rows

    def scalars(self):
        return self

    def first(self):
        return self._rows[0] if self._rows else None


class _Session:
    def __init__(self, profile, link):
        self._profile = profile
        self._link = link

    async def get(self, _model, _pk):
        return self._profile

    async def execute(self, _query):
        return _Result([self._link] if self._link is not None else [])


def _caller(tenant_id: uuid.UUID):
    from app.api import deps
    from app.core.security import AUDIENCE_ORG

    return deps.CurrentUser(
        user_id=uuid.uuid4(), tenant_id=tenant_id, role=Role.hr_manager,
        audience=AUDIENCE_ORG,
    )


def _world(filename: str, mime: str):
    profile_id, tenant_id = uuid.uuid4(), uuid.uuid4()
    profile = SimpleNamespace(
        id=profile_id,
        candidate_id=uuid.uuid4(),
        resume_url="s3://private/resumes/abc",
        resume_original_filename=filename,
        resume_mime_type=mime,
    )
    link = SimpleNamespace(profile_id=profile_id, tenant_id=tenant_id)
    return profile, _caller(tenant_id), _Session(profile, link)


@pytest.fixture
def granted(monkeypatch):
    reach_every_job(monkeypatch)


@pytest.fixture
def stored(monkeypatch):
    async def fetch(_profile):
        return b"%PDF-1.4 resume"

    monkeypatch.setattr(candidates_api, "fetch_resume_bytes", fetch)


def _assert_document_headers(headers) -> None:
    assert headers["Cache-Control"] == "private, no-store"
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.asyncio
async def test_the_resume_answers_the_file_itself_not_a_redirect(granted, stored):
    profile, user, session = _world("MyResume.pdf", "application/pdf")
    response = await candidates_api.resume_file(
        profile_id=profile.id, download=False, user=user, session=session
    )
    assert response.status_code == 200
    assert "location" not in response.headers
    assert response.body == b"%PDF-1.4 resume"
    assert response.headers["Content-Disposition"] == 'inline; filename="MyResume.pdf"'
    _assert_document_headers(response.headers)


@pytest.mark.asyncio
async def test_the_word_preview_carries_the_same_headers(granted, stored, monkeypatch):
    monkeypatch.setattr(
        candidates_api.reading, "read_document", lambda *_a: ["<p>Asha Rao</p>"]
    )
    profile, user, session = _world(
        "asha.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response = await candidates_api.preview_resume(
        profile_id=profile.id, user=user, session=session
    )
    assert response.status_code == 200
    assert b"Asha Rao" in response.body
    _assert_document_headers(response.headers)


def _query_parameters(path_suffix: str) -> set[str]:
    paths = app.openapi()["paths"]
    [path] = [p for p in paths if p.endswith(path_suffix)]
    return {p["name"] for p in paths[path]["get"].get("parameters", []) if p["in"] == "query"}


def test_no_resume_route_takes_a_token() -> None:
    assert _query_parameters("/resume-file") == {"download"}
    assert _query_parameters("/resume-preview") == set()


def test_both_resume_endpoints_are_mounted_under_the_same_prefix() -> None:
    """A DOCX goes to `resume-preview` and a PDF to `resume-file`; the frontend
    builds both from one prefix."""
    paths = set(app.openapi()["paths"])
    preview = {p for p in paths if p.endswith("/resume-preview")}
    fetch = {p for p in paths if p.endswith("/resume-file")}
    assert preview and fetch
    assert {p.rsplit("/", 1)[0] for p in preview} == {
        p.rsplit("/", 1)[0] for p in fetch
    }


# ── Sweep: no frontend link puts a token in a document address ──────────────

TOKEN_IN_ADDRESS = re.compile(
    r"[?&][A-Za-z_]*token="
    r"|\baccess_token\b"
    r"|\.set\(\s*[\"'][A-Za-z_]*token[\"']"
)

FRONTEND = (REPO / "frontend" / "app", REPO / "frontend" / "components", REPO / "frontend" / "lib")


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "`${API_BASE}/candidates/profiles/${id}/resume-file?access_token=${t}`",
        "`/files/report?token=${t}`",
        "url.searchParams.set('access_token', t)",
        'params.set("token", value)',
    ):
        assert TOKEN_IN_ADDRESS.search(sample), sample
    assert not TOKEN_IN_ADDRESS.search("`${API_BASE}/candidates/profiles/${id}/resume-file`")
    assert not TOKEN_IN_ADDRESS.search("<JoinFlow token={inviteToken(params)} />")


def test_no_frontend_link_builds_a_token_into_an_address() -> None:
    assert not sweep(TOKEN_IN_ADDRESS, roots=FRONTEND)


def test_the_resume_token_builder_is_gone() -> None:
    gone = re.compile(r"\bresume_access\b|\b(?:issue|verify)_resume_token\b|resume_signed_url_ttl|RESUME_SIGNED_URL_TTL")
    assert not sweep(
        gone,
        exempt=(REPO / "backend" / "tests" / "test_document_links.py",),
    )
