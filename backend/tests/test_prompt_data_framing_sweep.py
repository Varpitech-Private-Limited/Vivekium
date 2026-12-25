"""Every prompt builder frames its untrusted text (S3).

Candidate, resume, JD, project, web, recruiter free text and email replies are
DATA. A module that calls the model router (`invoke_llm`, `chat_completion`)
or renders a registry prompt (`registry.render`, `prompts.render`) must pass
that text through `app.prompts.fragments` (`as_data` for an element,
`as_json` for a JSON user turn) or through the safety screen
(`safety.screen`: `prepare`, `visible`, `steering`, `pieces`), or be named
below with the reason it needs neither. A new builder that skips both fails
here until it frames its data or says why it has none.

The sweep reads the AST, so a docstring that mentions `invoke_llm` is not a
call, and the allowlist is checked both ways: an entry for a module that no
longer builds a prompt is stale and fails too.
"""
from __future__ import annotations

import ast
import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"

ROUTER_CALLS = frozenset({"invoke_llm", "chat_completion"})
RENDER_OWNERS = frozenset({"registry", "prompts"})
FRAMING_ATTRS = {
    "fragments": frozenset({"as_data", "as_json"}),
    "screen": frozenset({"prepare", "visible", "steering", "pieces", "forms", "disguised"}),
}

#: Modules that build or send a prompt without framing in their own body, and
#: why that is safe. Each reason names where the framing happens instead.
ALLOWLIST: dict[str, str] = {
    "app/services/llm_router.py": "the router itself: it sends what a builder framed",
    "app/scripts/live_model_smoke.py": (
        "two fixed synthetic sentences; no untrusted text of any kind reaches it"
    ),
    "app/scripts/yukti_invariance.py": (
        "sends yukti.judge.build_messages (fragments framing) over a fixed synthetic "
        "resume and job; an engineer's hand-run measurement"
    ),
    "app/services/miti/live.py": (
        "builds no text: it sends miti.dimensions.render_prompt (fragments.as_data "
        "per evidence element) and miti.items' messages"
    ),
    "app/services/projects/ai_reasoning.py": (
        "sends the pack projects.evidence.build_evidence_pack built through "
        "screen.visible, the steering screen (sendable) and fragments.as_data"
    ),
    "app/services/answer_classification.py": (
        "not this lane's file: the reply is screened by its own `screened` "
        "(conversation_guardrails) and sent as one JSON value"
    ),
    "app/services/miti/items.py": (
        "not this lane's file: the answer is one JSON value under a system prompt "
        "carrying CANDIDATE_TEXT_IS_DATA; related passages are inspect_answer-"
        "sanitised. Owner to move to fragments.as_json"
    ),
    "app/services/yukti/judge.py": (
        "not this lane's file: anonymised resumes as JSON values under "
        "CANDIDATE_TEXT_IS_DATA. Owner to move to fragments.as_json"
    ),
}


def _builds_a_prompt(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in ROUTER_CALLS:
            return True
        if isinstance(func, ast.Attribute):
            if func.attr in ROUTER_CALLS:
                return True
            if (
                func.attr == "render" and isinstance(func.value, ast.Name)
                and func.value.id in RENDER_OWNERS
            ):
                return True
    return False


def _frames(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.attr in FRAMING_ATTRS.get(node.value.id, ())
        ):
            return True
    return False


def unframed(sources: dict[str, str]) -> tuple[list[str], list[str]]:
    """(builders that frame nothing, every builder found)."""
    builders, missing = [], []
    for rel, source in sorted(sources.items()):
        tree = ast.parse(source)
        if not _builds_a_prompt(tree):
            continue
        builders.append(rel)
        if not _frames(tree):
            missing.append(rel)
    return missing, builders


def _app_sources() -> dict[str, str]:
    return {
        path.relative_to(APP.parent).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(APP.rglob("*.py"))
        if "prompts" not in path.relative_to(APP).parts[:1]
    }


def test_every_prompt_builder_frames_its_untrusted_text() -> None:
    missing, builders = unframed(_app_sources())
    assert len(builders) >= 20, f"the sweep found only {builders}: it is looking in the wrong place"
    unexplained = sorted(set(missing) - set(ALLOWLIST))
    assert not unexplained, (
        "these build a prompt with no fragments.as_data / as_json and no safety "
        f"screen; frame the untrusted text or add a reasoned ALLOWLIST entry: {unexplained}"
    )


def test_every_allowlist_entry_is_still_a_builder_that_needs_it() -> None:
    missing, builders = unframed(_app_sources())
    stale = sorted(set(ALLOWLIST) - set(missing))
    assert not stale, f"these allowlist entries frame now or build no prompt: {stale}"
    assert all(reason.strip() for reason in ALLOWLIST.values())


def test_the_sweep_catches_a_new_unframed_builder() -> None:
    """Positive control: a raw interpolation fails, the same call framed passes."""
    bare = (
        "async def draft(text):\n"
        "    return await llm_router.invoke_llm('t', [{'role': 'user', 'content': text}])\n"
    )
    rendered = "SYSTEM = registry.render('x', resume=resume)\n"
    framed = (
        "async def draft(text):\n"
        "    return await llm_router.invoke_llm('t', [{'role': 'user', "
        "'content': fragments.as_data(text)}])\n"
    )
    screened = "async def draft(t):\n    kept, _ = screen.prepare(t)\n    return await invoke_llm('t', kept)\n"
    missing, builders = unframed(
        {"a.py": bare, "b.py": rendered, "c.py": framed, "d.py": screened, "e.py": "x = 1\n"}
    )
    assert builders == ["a.py", "b.py", "c.py", "d.py"]
    assert missing == ["a.py", "b.py"]
