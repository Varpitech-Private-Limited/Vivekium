"""Strict structured output (M2): every JSON call has a schema, and the setting
decides whether it is sent. Pure unit tests, no database and no network."""
from __future__ import annotations

import ast
import asyncio
import importlib
import pathlib
import re
from typing import Any

import pytest

from app.config import llm_providers, output_schemas
from app.core.config import get_settings
from app.services import llm_router
from app.services.llm_router import _RouterKey

APP_ROOT = pathlib.Path(__file__).resolve().parents[1] / "app"

#: Every `response_format_json=True` call in `app/`: (file, task type, schema
#: named at the call or None for the task's default). The sweep below counts
#: the call sites, so a new JSON call without a row here fails.
JSON_CALL_SITES: list[tuple[str, str, str | None]] = [
    ("services/answer_classification.py", "conversation_turn", None),
    ("services/assessment_conversation/writer.py", "interview_question_writing", "interview_question_set"),
    # The resume study and the conversation agent (Final Build Document 3 and 13C).
    ("services/assessment_conversation/agent.py", "interview_question_writing", "interview_resume_study"),
    ("services/assessment_conversation/agent.py", "interview_coverage", "interview_coverage_turn"),
    ("services/assessment_conversation/writer.py", "interview_question_writing", "interview_rubric"),
    # The sample answers of the rubric separation check (lane L4).
    ("services/assessment_conversation/writer.py", "rubric_writing", "interview_rubric_samples"),
    ("services/assessment_formats/evaluation.py", "answer_evaluation", "evidence_answer_evaluation"),
    ("services/bgv.py", "bgv_reply_extraction", None),
    ("services/company_research.py", "company_profile_research", None),
    ("services/gap_analysis.py", "gap_probe_writing", None),
    ("services/hiring/sutra.py", "skills_drafting", None),
    ("services/hiring/sutra.py", "assessment_context", None),
    ("services/jd_generation.py", "jd_generation", None),
    ("services/jd_generation.py", "jd_generation", "jd_document_prose"),
    ("services/leadership/draft.py", "leadership_draft", None),
    ("services/miti/items.py", "answer_evaluation", None),
    ("services/miti/pipeline.py", "dimension_evaluation", None),
    ("services/projects/ai_reasoning.py", "project_evidence", None),
    ("services/resume_parsing.py", "extraction", None),
    ("services/web_research.py", "bd_reach_evaluate", None),
    ("services/yukti/judge.py", "yukti_matching", None),
    ("services/yukti/judge.py", "yukti_matching", None),
    ("scripts/yukti_invariance.py", "yukti_matching", None),
]

#: `vhint/prose.invoke` passes `schema=prompt`, one call for these seven prompts.
VHINT_PROMPTS = (
    "vhint_tagging", "vhint_writing", "vhint_overall", "vhint_join_stay",
    "vhint_outcomes", "vhint_role_offer", "vhint_job_level",
)

#: The shapes strict mode cannot express (per-call keys), sent as
#: `strict: false` schemas. A new one is a reviewed decision.
NON_STRICT = {"dimension_evaluation", "vhint_tagging", "vhint_writing", "vhint_join_stay"}

_ALLOWED_KEYWORDS = {
    "type", "properties", "required", "additionalProperties", "items", "enum",
    "anyOf", "description", "$defs", "$ref",
}


@pytest.fixture
def strict_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_strict_json_schema", True)


@pytest.fixture
def strict_off(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_strict_json_schema", False)


def test_strict_schemas_are_on_by_default() -> None:
    """Verified live 2026-12-26 (docs/verification/HUMALLIGENCE_LIVE_SMOKE_2026-12-26.md)."""
    from app.core.config import Settings

    assert Settings.model_fields["llm_strict_json_schema"].default is True


def _walk_strict(node: Any, where: str, depth: int = 0) -> list[str]:
    problems: list[str] = []
    if depth > 10:
        return [f"{where}: deeper than 10 levels"]
    if not isinstance(node, dict):
        return problems
    unknown = set(node) - _ALLOWED_KEYWORDS
    if unknown:
        problems.append(f"{where}: unsupported keywords {sorted(unknown)}")
    types = node.get("type")
    if types == "object" or (isinstance(types, list) and "object" in types):
        props = node.get("properties", {})
        if node.get("additionalProperties") is not False:
            problems.append(f"{where}: additionalProperties must be false")
        if sorted(node.get("required", [])) != sorted(props):
            problems.append(f"{where}: every property must be required")
        for name, child in props.items():
            problems += _walk_strict(child, f"{where}.{name}", depth + 1)
    if "items" in node:
        problems += _walk_strict(node["items"], f"{where}[]", depth + 1)
    for index, option in enumerate(node.get("anyOf", [])):
        problems += _walk_strict(option, f"{where}|{index}", depth + 1)
    return problems


@pytest.mark.parametrize("name", sorted(output_schemas.SCHEMAS))
def test_every_schema_has_an_object_root(name: str) -> None:
    body, _strict = output_schemas.SCHEMAS[name]
    assert body["type"] == "object"
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name)


@pytest.mark.parametrize(
    "name", sorted(n for n, (_, strict) in output_schemas.SCHEMAS.items() if strict)
)
def test_every_strict_schema_obeys_the_strict_rules(name: str) -> None:
    body, _ = output_schemas.SCHEMAS[name]
    assert _walk_strict(body, name) == []


def test_the_rule_walker_catches_an_open_object() -> None:
    """Positive control for the walker above."""
    loose = {"type": "object", "properties": {"a": {"type": "string"}}}
    assert _walk_strict(loose, "x")


def test_only_the_reviewed_shapes_are_not_strict() -> None:
    assert {n for n, (_, strict) in output_schemas.SCHEMAS.items() if not strict} == NON_STRICT


def test_every_default_names_a_known_schema_for_a_known_task() -> None:
    for task, name in output_schemas.DEFAULT_SCHEMA_FOR_TASK.items():
        assert llm_providers.is_known_task(task), task
        assert name in output_schemas.SCHEMAS, name


def test_the_call_site_table_covers_every_json_call() -> None:
    """Counts `response_format_json=True` per file; the table must match."""
    counted: dict[str, int] = {}
    for path in sorted(APP_ROOT.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        hits = text.count("response_format_json=True")
        if hits and path.name != "llm_router.py":
            counted[path.relative_to(APP_ROOT).as_posix()] = hits
    table: dict[str, int] = {}
    for file, _task, _schema in JSON_CALL_SITES:
        table[file] = table.get(file, 0) + 1
    table["services/vhint/prose.py"] = 1
    assert counted == table
    assert sum(counted.values()) >= 20


def _parameter_calls() -> dict[str, list[tuple[str, str | None]]]:
    """Calls whose task or schema is a variable: every (task, schema) pair the
    caller can pass, read from the caller's own constants."""
    from app.services.assessment_conversation import writer
    from app.services.miti import items

    return {
        "services/vhint/prose.py": [("report_synthesis", prompt) for prompt in VHINT_PROMPTS],
        "services/assessment_conversation/writer.py": [
            (task, schema) for _prompt, task, schema in writer.WRITING.values()
        ],
        "services/miti/items.py": [
            (task, schema)
            for task in (items.EVALUATION_TASK, items.ADJUDICATION_TASK)
            for schema in (*items.SCHEMA_FOR_MODE.values(), None)
        ],
        "scripts/yukti_invariance.py": [("yukti_matching", None)],
    }


def _namespace(module: object, tree: ast.AST) -> dict[str, object]:
    """The module's globals plus every import in the file, function-local ones
    included (several callers import their constants inside the function)."""
    names: dict[str, object] = dict(vars(module))
    for node in ast.walk(tree):
        # Only the app's own modules: an optional vendor library imported
        # inside a function may not be installed here, and is never a task.
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("app"):
            source = importlib.import_module(str(node.module))
            for alias in node.names:
                value = getattr(source, alias.name, None)
                if value is None:
                    value = importlib.import_module(f"{node.module}.{alias.name}")
                names[alias.asname or alias.name] = value
    return names


def _resolve(names: dict[str, object], node: ast.expr) -> object:
    """A literal, or a module-level name or attribute, as the module sees it."""
    if isinstance(node, ast.Constant):
        return node.value
    return eval(compile(ast.Expression(node), "<site>", "eval"), dict(names))  # noqa: S307


def _json_call_sites() -> list[tuple[str, str, str | None]]:
    """Every call in `app/` passing `response_format_json=True`, read from the
    source: (file, task type, schema or None), or "<parameter>" for both when
    the call passes a variable."""
    sites: list[tuple[str, str, str | None]] = []
    for path in sorted(APP_ROOT.rglob("*.py")):
        if path.name == "llm_router.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "response_format_json=True" not in text:
            continue
        rel = path.relative_to(APP_ROOT).as_posix()
        module = importlib.import_module("app." + rel[:-3].replace("/", "."))
        tree = ast.parse(text)
        names = _namespace(module, tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            kws = {kw.arg: kw.value for kw in node.keywords}
            flag = kws.get("response_format_json")
            if not (isinstance(flag, ast.Constant) and flag.value is True):
                continue
            schema_node = kws.get("schema")
            try:
                task = str(_resolve(names, node.args[0]))
                schema = None if schema_node is None else str(_resolve(names, schema_node))
            except NameError:
                task, schema = "<parameter>", "<parameter>"
            sites.append((rel, task, schema))
    return sites


def test_every_json_call_site_resolves_a_schema(strict_on) -> None:
    """Read from the source, not the table: a JSON call on a task with no
    default schema and none named at the call would raise under strict mode."""
    sites = _json_call_sites()
    assert len(sites) >= 20
    parameters = _parameter_calls()
    pairs: list[tuple[str, str, str | None]] = []
    for file, task, schema in sites:
        if task == "<parameter>":
            assert file in parameters, f"{file}: declare the pairs it can pass"
            pairs += [(file, t, s) for t, s in parameters[file]]
        else:
            pairs.append((file, task, schema))
    unresolved = []
    for file, task, schema in pairs:
        try:
            shape = llm_router.request_shape(
                task, llm_providers.model_for(task), json_mode=True, schema=schema
            )
            assert shape.response_format["type"] == "json_schema"
        except ValueError:
            unresolved.append((file, task, schema))
    assert unresolved == []
    # The table below stays complete: every literal call site is in it.
    literal = {site for site in sites if site[1] != "<parameter>"}
    assert literal <= set(JSON_CALL_SITES), literal - set(JSON_CALL_SITES)


def test_the_sweep_catches_a_json_call_with_no_schema(strict_on) -> None:
    """Positive control: report_synthesis has several shapes and no default."""
    with pytest.raises(ValueError):
        llm_router.request_shape("report_synthesis", llm_providers.MODEL_TERRA, json_mode=True)


@pytest.mark.parametrize("file,task,schema", JSON_CALL_SITES)
def test_with_the_setting_on_no_call_site_sends_json_object(strict_on, file, task, schema) -> None:
    shape = llm_router.request_shape(
        task, llm_providers.model_for(task), json_mode=True, schema=schema
    )
    assert shape.response_format["type"] == "json_schema"
    assert shape.schema_mode in (output_schemas.MODE_STRICT, output_schemas.MODE_JSON_SCHEMA)


@pytest.mark.parametrize("prompt", VHINT_PROMPTS)
def test_every_vhint_prompt_has_a_schema(strict_on, prompt: str) -> None:
    shape = llm_router.request_shape(
        "report_synthesis", llm_providers.MODEL_TERRA, json_mode=True, schema=prompt
    )
    assert shape.response_format["json_schema"]["name"] == prompt


def test_a_json_task_without_a_schema_is_refused_when_strict(strict_on) -> None:
    with pytest.raises(ValueError, match="No output schema"):
        llm_router.request_shape("report_synthesis", llm_providers.MODEL_TERRA, json_mode=True)


@pytest.mark.parametrize("file,task,schema", JSON_CALL_SITES)
def test_with_the_setting_off_behaviour_is_unchanged(strict_off, file, task, schema) -> None:
    shape = llm_router.request_shape(
        task, llm_providers.model_for(task), json_mode=True, schema=schema
    )
    assert shape.response_format == {"type": "json_object"}
    assert shape.schema_mode == output_schemas.MODE_JSON_OBJECT


def test_a_text_call_has_no_response_format(strict_on) -> None:
    shape = llm_router.request_shape("report_synthesis", llm_providers.MODEL_TERRA, json_mode=False)
    assert shape.response_format is None
    assert shape.schema_mode == output_schemas.MODE_TEXT


def _install(monkeypatch) -> list[dict[str, Any]]:
    """A call layer that records the payload it would send, with no network."""
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(
        llm_router, "key_for_model", lambda model: _RouterKey(api_key="k", fingerprint="fp")
    )

    async def _call(client, key, model, messages, json_mode, max_tokens, shape=None):
        sent.append(
            llm_router.build_payload(
                model=model, messages=messages, json_mode=json_mode, max_tokens=max_tokens,
                response_format=shape.response_format if shape else None,
            )
        )
        return llm_router._Result(content='{"equivalent": true, "reason": "same"}')

    monkeypatch.setattr(llm_router, "_call_openai", _call)
    llm_router.reset_provider_stats()
    return sent


def test_the_router_sends_the_schema_when_strict(monkeypatch, strict_on) -> None:
    sent = _install(monkeypatch)
    asyncio.run(
        llm_router.invoke_llm(
            "gap_probe_writing", [{"role": "user", "content": "a b"}], response_format_json=True
        )
    )
    fmt = sent[0]["response_format"]
    assert fmt["type"] == "json_schema"
    assert fmt["json_schema"]["name"] == "gap_probes"
    assert fmt["json_schema"]["strict"] is True
    assert "json" in sent[0]["messages"][0]["content"]


def test_the_router_sends_json_object_when_off(monkeypatch, strict_off) -> None:
    sent = _install(monkeypatch)
    asyncio.run(
        llm_router.invoke_llm(
            "gap_probe_writing", [{"role": "user", "content": "a b"}], response_format_json=True
        )
    )
    assert sent[0]["response_format"] == {"type": "json_object"}


def test_a_schema_name_needs_json_mode() -> None:
    with pytest.raises(ValueError, match="response_format_json"):
        asyncio.run(
            llm_router.invoke_llm(
                "gap_probe_writing", [{"role": "user", "content": "x"}], schema="gap_probes"
            )
        )
