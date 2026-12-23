"""A resume comes from a stranger and is read before anything else.

A hostile file is refused while the upload form is still open, in a sentence
the person can act on, and it is read only in a process that can be killed. An
ordinary resume reads exactly as it did before that process existed.
"""
from __future__ import annotations

import hashlib
import io
import json
import pathlib
import re
import tracemalloc
import zipfile

import docx
import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.core.db import get_engine, superadmin_scope
from app.main import app
from app.services import direct_uploads, document_text, resume_parsing
from app.services.projects import invisible_text, parsers, reading
from tests import fake_s3, portal_fixtures
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.direct_upload_fixtures import MemoryKv
from tests.project_fixtures import SAMPLES, pdf_bytes, zip_bytes
from tests.test_invisible_text import build_docx
from tests.test_project_evidence import small_limits
from tests.test_project_hostile_files import _late, _utf16, _with_member, _zip64
from tests.test_resume_parse_embedding_failure import _drop, _seed, _stored

DOCX = SAMPLES["report.docx"]
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
RESUMES = pathlib.Path(__file__).resolve().parents[1] / "demo_resumes"


def _oversized() -> bytes:
    """A few kilobytes that unpack to more than the limit."""
    with zipfile.ZipFile(io.BytesIO(DOCX)) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    return zip_bytes({**members, "word/media/a.bin": b"\0" * (70 * 1024 * 1024)})


HOSTILE = {
    "a document type with entities": _with_member(DOCX, "word/document.xml", _late),
    "a document type in UTF-16": _with_member(DOCX, "word/styles.xml", _utf16),
    "a ZIP64 directory": _zip64(DOCX),
    "an expansion past the limit": _oversized(),
}


# ── 1. Through the real upload route ─────────────────────────────────────────


@pytest.fixture
async def candidate(monkeypatch):
    """(HTTP client signed in as a real candidate, the bucket)."""
    store = fake_s3.install(monkeypatch)
    MemoryKv().install(monkeypatch)
    engine, factory = portal_fixtures.engine_and_factory()
    person = await create_candidate_session(factory)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test",
            cookies=person.cookies(), headers=person.headers(),
        ) as client:
            yield client, store
    finally:
        await close_candidate_session(factory, person)
        await get_engine().dispose()  # the app's own, opened in this test's loop
        await engine.dispose()


async def _upload(client, store, data: bytes, name: str = "cv.docx", kind: str = WORD) -> tuple[str, dict]:
    """Sign, PUT to the bucket, fire the object-created event, ask the state:
    what the browser and storage do between them."""
    signed = await client.post(
        "/api/v1/uploads/resume",
        json={"filename": name, "content_type": kind, "size_bytes": len(data)},
    )
    assert signed.status_code == 201, signed.text
    upload_id = signed.json()["upload_id"]
    key = direct_uploads.incoming_key(upload_id)
    store.objects[key] = data
    await direct_uploads.verify(key)
    return upload_id, (await client.get(f"/api/v1/uploads/{upload_id}")).json()


async def _keep(client, upload_id: str) -> httpx.Response:
    return await client.put("/api/v1/portal/me/resume", data={"resume_upload_id": upload_id})


@pytest.mark.parametrize("name", HOSTILE)
async def test_a_hostile_resume_is_refused_and_another_file_is_taken(candidate, name) -> None:
    client, store = candidate
    upload_id, state = await _upload(client, store, HOSTILE[name])
    assert state == {"state": "rejected", "message": reading.REFUSED["unsafe"]}
    assert not store.objects, "the file is not kept"
    refused = await _keep(client, upload_id)
    assert refused.status_code == 422 and reading.REFUSED["unsafe"] in refused.text
    assert (await client.get("/api/v1/portal/me/resume")).json()["has_resume"] is False

    good, state = await _upload(client, store, DOCX)
    assert state["state"] == "ready"
    kept = await _keep(client, good)
    assert kept.status_code == 200, kept.text
    assert kept.json()["has_resume"] and kept.json()["problem"] is None


async def test_a_resume_that_takes_too_long_is_stopped_and_refused(candidate, monkeypatch) -> None:
    client, store = candidate
    monkeypatch.setattr(reading, "DOCUMENT_SECONDS", 0.05)  # less than any start of the process
    started = []
    real = reading.subprocess.Popen
    monkeypatch.setattr(
        reading.subprocess, "Popen", lambda *a, **k: started.append(real(*a, **k)) or started[-1]
    )
    _upload_id, state = await _upload(client, store, DOCX)
    assert state == {"state": "rejected", "message": reading.REFUSED["slow"]}
    assert started and all(child.poll() is not None for child in started)


async def test_a_damaged_pdf_is_refused_and_a_scanned_one_is_taken(candidate) -> None:
    client, store = candidate
    _id, state = await _upload(client, store, b"%PDF-1.7\nnothing", "cv.pdf", "application/pdf")
    assert state == {"state": "rejected", "message": reading.REFUSED["unreadable"]}
    _id, state = await _upload(client, store, pdf_bytes(""), "cv.pdf", "application/pdf")
    assert state["state"] == "ready", "a page without text is read, and holds none"


# ── 2. Every other place that opens one ──────────────────────────────────────


@pytest.mark.parametrize("kind", ["resume", "sourced-resume", "kpi-file"])
@pytest.mark.parametrize("name", HOSTILE)
def test_every_kind_that_is_read_later_is_checked_on_arrival(kind, name) -> None:
    with pytest.raises(HTTPException) as refused:
        direct_uploads.KINDS[kind].check(HOSTILE[name], "file.docx", WORD)
    assert refused.value.status_code == 422
    assert refused.value.detail == reading.REFUSED["unsafe"]


@pytest.mark.parametrize("part", ["text", "html"])
def test_a_stored_hostile_file_is_not_opened_for_the_preview_either(part) -> None:
    for data in HOSTILE.values():
        with pytest.raises(reading.DocumentRefused):
            reading.read_document(data, "cv.docx", part)
    assert reading.read_document(DOCX, "cv.docx", "html")[0] == "<h2>Dissolution method validation</h2>"


async def test_an_old_stored_file_leaves_a_reason_and_not_a_silent_empty_profile(monkeypatch) -> None:
    async def stored(_profile):
        return HOSTILE["a ZIP64 directory"]

    monkeypatch.setattr(resume_parsing, "fetch_resume_bytes", stored)
    monkeypatch.setattr(resume_parsing, "profile_has_resume", lambda _profile: True)
    candidate_id, profile = await _seed()
    engine, factory = portal_fixtures.engine_and_factory()
    try:
        async with factory() as session:
            async with superadmin_scope(session):
                await session.execute(
                    text("UPDATE profiles SET resume_text = NULL WHERE id = :p"), {"p": profile}
                )
                await session.commit()
        async with factory() as session:
            await session.begin()
            async with superadmin_scope(session):
                await resume_parsing.parse_resume(session, profile)
        async with factory() as session:
            async with superadmin_scope(session):
                scan = await session.scalar(
                    text("SELECT intake_scan_json FROM profiles WHERE id = :p"), {"p": profile}
                )
        assert scan == {"refused": reading.REFUSED["unsafe"]}
        assert (await _stored(profile))["resume_text"] == ""
    finally:
        await _drop(candidate_id)
        await engine.dispose()


def test_nothing_else_in_the_service_opens_an_office_file_or_a_pdf() -> None:
    """A new reader of uploaded files goes through `reading`, not beside it."""
    root = pathlib.Path(resume_parsing.__file__).resolve().parents[1]
    opens = re.compile(r"docx\.Document\(|PdfReader\(|[^.\w]Document\(io|ZipFile\(|load_workbook\(")
    found = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*.py") if opens.search(path.read_text(encoding="utf-8"))
    }
    assert found == {
        "services/document_text.py", "services/projects/archive_safety.py",
        "services/projects/invisible_text.py", "services/projects/parsers.py",
    }, "these run in the reading process"


# ── 3. A small file stays small ──────────────────────────────────────────────


def _merged(columns: int, words: str) -> bytes:
    """One row whose only cell says it covers `columns` columns."""
    document = docx.Document()
    cell = document.add_table(rows=1, cols=1).cell(0, 0)
    cell.text = words
    cell._tc.grid_span = columns
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def test_a_merged_cell_is_read_once_however_wide_it_says_it_is() -> None:
    data = _merged(2_000_000_000, "Led the audit")
    read = reading.read_document(data, "cv.docx")
    assert read["text"] == "Led the audit" and read["scan"]["scan_limitation"] is None
    assert reading.read_document(data, "cv.docx", "html") == [
        '<table><tr><td colspan="63">Led the audit</td></tr></table>'
    ]
    assert parsers.parse_file("a.docx", data, small_limits()).findings[0].excerpt == (
        "Table with columns Led the audit"
    )


def test_a_cell_merged_down_is_read_once() -> None:
    document = docx.Document()
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).merge(table.cell(1, 0)).text = "Kafka"
    table.cell(0, 1).text, table.cell(1, 1).text = "2021", "2022"
    out = io.BytesIO()
    document.save(out)
    assert document_text._word_text(out.getvalue()) == "Kafka\n2021\n2022"
    assert document_text._word_html(out.getvalue(), "") == [
        "<table><tr><td>Kafka</td><td>2021</td></tr><tr><td></td><td>2022</td></tr></table>"
    ]


def _repeating_pdf(levels: int) -> bytes:
    """Forms that each draw the next one ten times: ten to the power `levels`
    lines from a file of a few kilobytes."""
    def stream(extra: bytes, body: bytes) -> bytes:
        return b"<< %s /Length %d >>\nstream\n%s\nendstream" % (extra, len(body), body)

    font = b"/Font << /F1 4 0 R >>"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 5 0 R "
        b"/Resources << /XObject << /X 6 0 R >> " + font + b" >> >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        stream(b"", b"/X Do"),
    ]
    for level in range(levels):
        objects.append(stream(
            b"/Type /XObject /Subtype /Form /BBox [0 0 612 792] /Resources << /XObject << /X %d 0 R >> %s >>"
            % (len(objects) + 2, font),
            b"/X Do\n" * 10,
        ))
    objects.append(stream(
        b"/Type /XObject /Subtype /Form /BBox [0 0 612 792] /Resources << " + font + b" >>",
        b"BT /F1 12 Tf 72 720 Td (" + b"word " * 200 + b") Tj ET",
    ))
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return out + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref)


def _long_slide() -> bytes:
    line = "<a:p><a:r><a:t>word</a:t></a:r>"
    slide = f'<p:sld xmlns:p="p" xmlns:a="a">{line * 1_500}{"</a:p>" * 1_500}</p:sld>'
    return _with_member(SAMPLES["deck.pptx"], "ppt/slides/slide1.xml", lambda _old: slide.encode())


@pytest.mark.parametrize("read", [
    lambda: document_text._word_text(_paragraphs()),
    lambda: document_text._word_html(_paragraphs(), ""),
    lambda: document_text._pdf_text(_repeating_pdf(5)),
], ids=["word", "word preview", "pdf"])
def test_reading_stops_at_the_limit_and_not_after_it(read, monkeypatch) -> None:
    monkeypatch.setattr(parsers, "MAX_TEXT_CHARS", 20_000)
    tracemalloc.start()
    try:
        with pytest.raises(parsers.Unreadable, match="more text than the limit"):
            read()
        assert tracemalloc.get_traced_memory()[1] < 60_000_000
    finally:
        tracemalloc.stop()


def _paragraphs() -> bytes:
    document = docx.Document()
    for _ in range(300):
        document.add_paragraph("word " * 40)
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def test_a_slide_that_repeats_itself_is_cut_at_the_limit(monkeypatch) -> None:
    kept: list[int] = []
    real = parsers._document
    monkeypatch.setattr(parsers, "_document", lambda path, data, cls, sections, *rest: (
        kept.append(sum(len(s.heading or "") + len(s.text) for s in sections))
        or real(path, data, cls, sections, *rest)
    ))
    limits = small_limits(max_text_chars_per_file=60_000)
    artifact = parsers.parse_file("a.pptx", _long_slide(), limits)
    assert "Only the first slides" in artifact.limitation
    assert kept[0] < 70_000, "whole, this slide is over four million characters"


def test_a_long_sheet_says_that_only_its_first_rows_were_read() -> None:
    def sheet(rows: int) -> bytes:
        row = '<row><c t="str"><v>Region</v></c><c t="str"><v>Sales</v></c></row>'
        return _with_member(
            SAMPLES["model.xlsx"], "xl/worksheets/sheet1.xml",
            lambda _old: f"<worksheet><sheetData>{row * rows}</sheetData></worksheet>".encode(),
        )

    note = "Only the first 200 rows of each sheet were read."
    assert note in (parsers.parse_file("a.xlsx", sheet(201), small_limits()).limitation or "")
    assert note not in (parsers.parse_file("a.xlsx", sheet(200), small_limits()).limitation or "")


def test_an_answer_that_is_too_long_is_a_refusal_and_stops_the_child(monkeypatch) -> None:
    monkeypatch.setattr(reading, "MAX_ANSWER_BYTES", 100)
    with reading.Reader(small_limits()) as reader:
        for ask in (
            lambda: reader.document("text", DOCX, "cv.docx"),
            lambda: reader.read("a.docx", DOCX, 20),
        ):
            child = reader._child = reader._start()
            try:
                assert not ask().supported
            except reading.DocumentRefused as refused:
                assert str(refused) == reading.REFUSED["unreadable"]
            assert child.poll() is not None and reader._child is None


# ── 4. An ordinary resume reads as it did ────────────────────────────────────

#: The text, scan record and normalised text of the thirty resumes in
#: `demo_resumes`, as the code before the reading process gave them.
BEFORE = "b2aa7d40b859d3b2c7ba4ee76df2e82cd1780ba7ef23c06046c5e35bf00e2181"


def test_ordinary_resumes_read_exactly_as_before() -> None:
    now = {}
    with reading.Reader() as reader:
        for path in sorted(RESUMES.glob("*.docx")):
            read = reader.document("text", path.read_bytes(), path.name)
            scan = invisible_text.IntakeScan.from_dict(read["scan"])
            now[path.name] = [read["text"], scan.as_json(), scan.normalised_text]
    assert len(now) == 30 and all(value[0] for value in now.values())
    assert hashlib.sha256(json.dumps(now, sort_keys=True).encode()).hexdigest() == BEFORE


def test_a_scan_with_a_finding_comes_back_whole() -> None:
    data = build_docx(hidden=True)
    read = reading.read_document(data, "cv.docx")
    direct = invisible_text.scan_document("cv.docx", data, read["text"])
    assert direct.flagged
    assert invisible_text.IntakeScan.from_dict(read["scan"]) == direct
