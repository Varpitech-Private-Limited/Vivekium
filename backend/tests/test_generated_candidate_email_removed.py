"""Generated candidate email is gone, and stays gone (owner, 2026-12-21).

WHAT WAS REMOVED
----------------
* The model path in `lifecycle_email` and its thirteen `email_*` prompts. Every
  lifecycle email is now a fixed template (`lifecycle_email.TEMPLATES`).
* The evidence that fed it: `api/emails._strengths_prose` and the
  `generation_sufficiency` gate for lifecycle and outreach email.
* `/api/v1/outreach` (preview, send, status), its service
  `outreach_content`, its schemas and its two prompts. No screen called it, and
  its "next round" email was a model praising the candidate's evidenced skills,
  which is the exact email the owner rejected.

WHAT SURVIVES, DELIBERATELY
---------------------------
* The `email_composition` task type: the BGV Agent still drafts the request to
  a previous employer's HR, which a recruiter reviews (company-facing facts).
* The `outreach_direct` pass-through template name: the skills reminder sends
  through it, and tenant rows of that name already exist.
"""
from __future__ import annotations

import pathlib
import re

from app.main import app
from app.services import lifecycle_email
from tests.removal_sweep import sweep

THIS_FILE = pathlib.Path(__file__)

GONE = re.compile(
    r"\boutreach_content\b"
    r"|\bgenerate_outreach_email\b"
    r"|\boutreach_email_system\b"
    r"|\bschemas\.outreach\b"
    r"|\bOutreachComposeIn\b"
    r"|/api/v1/outreach\b"
    r"|\"outreach\": outreach\b"
    r"|\bapi/outreach\b"
    r"|\bEMAIL_TYPE_PROMPTS\b"
    r"|\blifecycle_email_state\b"
    r"|\bGENERIC_STRENGTHS_PLACEHOLDER\b"
    r"|\b_strengths_prose\b"
    r"|prompts/email_(?:shortlist|rejected|hold|generation)\b"
)


def test_outreach_routes_are_not_served() -> None:
    paths = app.openapi()["paths"]
    assert not [p for p in paths if p.startswith("/api/v1/outreach")]


def test_lifecycle_email_has_no_model_path() -> None:
    source = pathlib.Path(lifecycle_email.__file__).read_text(encoding="utf-8")
    assert "llm_router" not in source and "invoke_llm" not in source
    assert lifecycle_email.draft("rejected", {"company_name": "Acme"})["generated_by_ai"] is False


def test_no_email_prompt_files_remain() -> None:
    prompts = pathlib.Path(lifecycle_email.__file__).parents[1] / "prompts"
    left = sorted(
        p.name for p in prompts.glob("email_*.txt")
    ) + sorted(p.name for p in prompts.glob("outreach_*.txt"))
    assert not left, left


def test_no_source_still_carries_them() -> None:
    hits = sweep(GONE, exempt=(THIS_FILE,))
    assert not hits, "generated candidate email is back:\n" + "\n".join(hits)


def test_the_sweep_sees_the_patterns_it_forbids() -> None:
    samples = {
        "from app.services import outreach_content": True,
        "await generate_outreach_email(c, j, co)": True,
        "EMAIL_TYPE_PROMPTS[email_type]": True,
        'apiPost("/api/v1/outreach/preview")': True,
        '"outreach": outreach,': True,
        "gs.lifecycle_email_state(t, {})": True,
        '"outreach_direct"': False,
        "lifecycle_email.draft(t, ctx)": False,
    }
    for text, expected in samples.items():
        assert bool(GONE.search(text)) is expected, text
