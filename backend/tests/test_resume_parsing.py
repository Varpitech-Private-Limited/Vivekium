"""Text-extraction tests for the resume parser (Track B).

Covers DOCX (python-docx, including tables), PDF (pypdf), format sniffing when
the extension is missing, and that an empty, corrupt or wrong-format file is
refused in a sentence instead of reading as a resume with nothing in it.

The DOCX fixture is generated in-process with python-docx so there is no binary
blob checked into the repo. The PDF fixture is a tiny hand-built one-page PDF.
"""
import io
import uuid
from types import SimpleNamespace

import pytest

from app.services import resume_parsing
from app.services.projects import reading


def _text(data: bytes, filename: str | None) -> str:
    return reading.read_document(data, filename)["text"]


def _make_docx(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    import docx

    document = docx.Document()
    for p in paragraphs:
        document.add_paragraph(p)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r, row in enumerate(table_rows):
            for c, val in enumerate(row):
                table.cell(r, c).text = val
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


# ── DOCX ─────────────────────────────────────────────────────────────────────

def test_extract_docx_paragraphs():
    data = _make_docx(["Jane Doe", "Senior Engineer", "Python, FastAPI, Postgres"])
    text = _text(data, "resume.docx")
    assert "Jane Doe" in text
    assert "FastAPI" in text


def test_extract_docx_includes_table_cells():
    data = _make_docx(
        ["Experience"],
        table_rows=[["Company", "Role"], ["Acme Corp", "Lead Developer"]],
    )
    text = _text(data, "resume.docx")
    assert "Acme Corp" in text
    assert "Lead Developer" in text


def test_extract_docx_empty_document_returns_empty_string():
    data = _make_docx([])
    assert _text(data, "empty.docx") == ""


def test_extract_docx_sniffed_without_extension():
    # Cloudinary raw URLs can drop the extension — bytes start with "PK" (zip).
    data = _make_docx(["No extension here"])
    assert "No extension here" in _text(data, "download")


# ── PDF ──────────────────────────────────────────────────────────────────────

def _make_pdf(body_text: str) -> bytes:
    """Build a valid single-page PDF with a correct cross-reference table so
    strict pypdf parsers accept it (no PDF-writer library is installed)."""
    stream = f"BT /F1 24 Tf 72 700 Td ({body_text}) Tj ET".encode("latin-1")
    objs = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]"
        b"/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += b"xref\n0 %d\n" % (len(objs) + 1)
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<</Size %d/Root 1 0 R>>\n" % (len(objs) + 1)
    out += b"startxref\n%d\n%%%%EOF" % xref_pos
    return bytes(out)


def test_extract_pdf_text():
    text = _text(_make_pdf("Hello Resume"), "resume.pdf")
    assert "Hello Resume" in text


def test_extract_pdf_sniffed_without_extension():
    text = _text(_make_pdf("Hello Resume"), "download")
    assert "Hello Resume" in text


# ── Garbage and empty files are refused ───────────────────────────────────────────

@pytest.mark.parametrize(
    "data,filename",
    [
        (b"", "resume.pdf"),
        (b"", "resume.docx"),
        (b"", "unknown"),
        (b"not a real document at all", "resume.pdf"),
        (b"not a real document at all", "resume.docx"),
        (b"\x00\x01\x02\x03garbage", "resume.docx"),
        (b"random bytes with no magic", "unknown"),
    ],
)
def test_a_file_that_cannot_be_read_is_refused_in_a_plain_sentence(data, filename):
    # Never an empty text: that looked like a resume with nothing in it.
    with pytest.raises(reading.DocumentRefused, match="upload the new copy"):
        _text(data, filename)


def test_a_file_without_a_name_is_read_by_its_first_bytes():
    assert "Hello Resume" in _text(_make_pdf("Hello Resume"), None)


# ── Structured extraction short-circuits on empty text (no LLM call) ─────────

@pytest.mark.asyncio
async def test_extract_structured_fields_empty_text_no_llm(monkeypatch):
    called = False

    async def _boom(*a, **k):
        nonlocal called
        called = True
        raise AssertionError("LLM must not be called for empty text")

    monkeypatch.setattr(resume_parsing.llm_router, "chat_completion", _boom)
    result = await resume_parsing.extract_structured_fields("   ")
    assert called is False
    assert result == {
        "skills": [],
        "total_experience_years": None,
        "education": [],
        "employment_history": [],
    }


@pytest.mark.asyncio
async def test_extract_structured_fields_non_json_degrades_to_empty(monkeypatch):
    async def _prose(*a, **k):
        return "Sorry, I can't help with that."

    monkeypatch.setattr(resume_parsing.llm_router, "chat_completion", _prose)
    result = await resume_parsing.extract_structured_fields("some real resume text")
    assert result == {
        "skills": [],
        "total_experience_years": None,
        "education": [],
        "employment_history": [],
    }


@pytest.mark.asyncio
async def test_extract_structured_fields_valid_json(monkeypatch):
    async def _ok(*a, **k):
        return (
            '{"skills": ["Python"], "total_experience_years": 5, '
            '"education": [{"degree": "BE", "institution": "X", "year": 2015}], '
            '"employment_history": [{"company": "Acme", "title": "Dev", '
            '"start": "2018-01", "end": null}]}'
        )

    monkeypatch.setattr(resume_parsing.llm_router, "chat_completion", _ok)
    result = await resume_parsing.extract_structured_fields("real text")
    assert result["skills"] == ["Python"]
    assert result["total_experience_years"] == 5
    assert result["employment_history"][0]["company"] == "Acme"


@pytest.mark.asyncio
async def test_parse_resume_indexes_text_when_llm_is_unavailable(monkeypatch):
    profile = SimpleNamespace(
        id=uuid.uuid4(),
        candidate_id=uuid.uuid4(),
        resume_text="Python FastAPI PostgreSQL",
        parsed_fields_json=None,
        embedding=None,
    )

    class _Session:
        committed = False

        async def get(self, _model, _profile_id):
            return profile

        async def commit(self):
            self.committed = True

    async def _llm_down(*_args, **_kwargs):
        raise resume_parsing.llm_router.LLMUnavailableError("quota exhausted")

    async def _embed(texts):
        assert texts == ["Python FastAPI PostgreSQL"]
        return [[0.25] * 1024]

    session = _Session()
    monkeypatch.setattr(resume_parsing, "extract_structured_fields", _llm_down)
    monkeypatch.setattr(resume_parsing, "embed", _embed)

    await resume_parsing.parse_resume(session, uuid.uuid4())

    assert session.committed is True
    assert profile.parsed_fields_json == resume_parsing._EMPTY_PARSED_FIELDS
    assert profile.embedding == [0.25] * 1024


def test_an_email_is_found_in_time_that_grows_with_the_text() -> None:
    import time

    started = time.perf_counter()
    assert resume_parsing.extract_email("a" * 400_000) is None
    assert resume_parsing.extract_email("a@" * 200_000) is None
    assert resume_parsing.extract_email("a@" + "b." * 200_000 + "1") is None
    assert resume_parsing.extract_phone("1 " * 200_000 + "x") is not None
    assert resume_parsing.extract_full_name(" " * 400_000 + "x") is None
    assert time.perf_counter() - started < 3.0


@pytest.mark.parametrize(("text", "found"), [
    ("9876543210\n12 MG Road", "9876543210"),
    ("+91 98765 43210\n500081", "+919876543210"),
    ("2018 - 2022\nMobile: 98765-43210", "9876543210"),
    ("2018 - 2022, 98765 43210", "9876543210"),
    # No mobile on any line: the first run of digits, as before.
    ("Tel 040 2345 6789", "04023456789"),
    ("no number", None),
])
def test_the_phone_number_is_read_from_one_line(text, found) -> None:
    assert resume_parsing.extract_phone(text) == found


@pytest.mark.parametrize(("text", "found"), [
    ("Mail: Asha.Rao+jobs@mail.example.co.in, Pune", "asha.rao+jobs@mail.example.co.in"),
    (f"{'a' * 64}@x.org", f"{'a' * 64}@x.org"),
    (f"{'a' * 65}@x.org then b@x.org", "b@x.org"),
])
def test_an_email_is_read_whole_or_not_at_all(text, found) -> None:
    assert resume_parsing.extract_email(text) == found


@pytest.mark.asyncio
async def test_the_parse_stores_the_expected_pay_the_resume_states(monkeypatch):
    """Read by code beside the model's fields; the model never returns pay."""
    from app.services import recruiter_columns

    profile = SimpleNamespace(
        id=uuid.uuid4(), candidate_id=uuid.uuid4(),
        resume_text="Kafka\nCurrent CTC: 60 LPA\nExpected pay: Rs 1.15 crore",
        parsed_fields_json=None, embedding=None,
    )

    class _Session:
        async def get(self, _model, _profile_id):
            return profile

        async def commit(self):
            return None

    async def _fields(*_args, **_kwargs):
        return dict(resume_parsing._EMPTY_PARSED_FIELDS)

    async def _embed(texts):
        return [[0.25] * 1024]

    monkeypatch.setattr(resume_parsing, "extract_structured_fields", _fields)
    monkeypatch.setattr(resume_parsing, "embed", _embed)
    await resume_parsing.parse_resume(_Session(), uuid.uuid4())
    assert profile.parsed_fields_json[recruiter_columns.RESUME_EXPECTED_PAY_KEY] == "Rs 1.15 crore"
