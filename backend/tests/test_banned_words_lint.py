"""V-14 banned-word lint: email templates, frontend copy and generated text.

One list: `vhint.text_rules._BANNED`, the same pattern that refuses a generated
V-HINT Analysis (generated text is linted there, at generation). This test
applies it, plus the em dash, to the two surfaces a release ships verbatim:

* the string constants of the modules that render emails, and of the V-HINT
  and BGV modules that send emails or print report words (docstrings excluded);
* frontend copy: JSX text and string literals that contain a space (a sentence,
  not a status code such as "verified"), with comments stripped.

The landing page's stricter list ("first", "only", "hiring") stays in
`frontend/lib/landing-copy.test.tsx`; V-14 scopes those words to that page.
CI runs this file as its own step, so a hit fails the build.
"""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

from app.services.vhint.text_rules import _BANNED

BACKEND = pathlib.Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"
EM_DASH = chr(0x2014)

EMAIL_MODULES = (
    "app/services/email_render.py",
    "app/services/lifecycle_email.py",
    "app/services/security_email.py",
    "app/services/candidate_message_notifications.py",
    # V-HINT and BGV: the emails they send and the words the report prints.
    "app/services/bgv_runs.py",
    "app/services/bgv_autostart.py",
    "app/services/report_access.py",
    "app/services/vhint/spec.py",
    "app/services/vhint/facts.py",
    "app/services/vhint/pdf.py",
)

#: Owner-decided lines that contain a guarded word, allowed by phrase only
#: (LANDING_PAGE.md section 10, V_HINT_ANALYSIS.md section 18).
ALLOWED_PHRASES = (
    "Not verified",
    # The owner's legal text (LEGAL_PAGES.md, 2026-12-21): each denies a guarantee.
    "not a guarantee of a person's future performance",
    "can be guaranteed to be completely secure",
    "they are not guarantees, certifications",
    "do not guarantee uninterrupted",
    # The founder's website brief, word for word (W-102, Humalligence Lab page).
    "design a right and genuine solution",
    "We build only where there is a genuine need",
)


def hits(text: str) -> list[str]:
    for phrase in ALLOWED_PHRASES:
        text = text.replace(phrase, "")
    found = [match.group(0) for match in _BANNED.finditer(text)]
    return found + ([EM_DASH] if EM_DASH in text else [])


def _email_strings(path: pathlib.Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings
    ]


_COMMENT = re.compile(r"/\*.*?\*/|(?<![:\"'`\\])//[^\n]*", re.DOTALL)
_STRING = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`")
_JSX_TEXT = re.compile(r">([^<>{}]+)<")


def _frontend_copy(source: str) -> list[str]:
    source = _COMMENT.sub("", source)
    literals = [s[1:-1] for s in _STRING.findall(source) if " " in s.strip()]
    return literals + _JSX_TEXT.findall(source)


def _frontend_files() -> list[pathlib.Path]:
    return [
        path
        for folder in ("app", "components", "lib")
        for path in (FRONTEND / folder).rglob("*.ts*")
        if ".test." not in path.name and "node_modules" not in path.parts
    ]


def test_no_banned_word_in_any_email_template() -> None:
    found = [
        f"{module}:{line}: {hits(value)}"
        for module in EMAIL_MODULES
        for line, value in _email_strings(BACKEND / module)
        if hits(value)
    ]
    assert found == []


def test_no_banned_word_in_frontend_copy() -> None:
    files = _frontend_files()
    if not files:
        pytest.skip("frontend/ is not in this checkout (the backend image)")
    assert len(files) > 100, "the frontend sweep found too few files to be a sweep"
    found = [
        f"{path.relative_to(FRONTEND)}: {hits(text)} in {text.strip()[:80]!r}"
        for path in files
        # Job titles as the server's own list has them, read and never shown.
        if path.name != "it-role.ts"
        for text in _frontend_copy(path.read_text(encoding="utf-8"))
        if hits(text)
    ]
    assert found == []


@pytest.mark.parametrize(
    "line",
    [
        "Your previous employer has not responded yet",
        "Proofs verified.",
        "It predicts success.",
        "Guaranteed results.",
        "An end-to-end talent acquisition tool.",
        "Authentic documents.",
        f"Words {EM_DASH} not numbers.",
    ],
)
def test_the_lint_catches_each_banned_word(line: str) -> None:
    """Positive control: each word is caught in JSX text and in a string."""
    for source in (f"<p>{line}</p>", f'setError("{line}");'):
        assert any(hits(text) for text in _frontend_copy(source)), source


def test_owner_lines_status_codes_and_comments_pass() -> None:
    source = (
        '<dd>As the candidate stated them. Not verified.</dd>\n'
        'if (status === "verified") {}\n'
        "// a verified checkout moves the ledger\n"
    )
    assert [text for text in _frontend_copy(source) if hits(text)] == []
