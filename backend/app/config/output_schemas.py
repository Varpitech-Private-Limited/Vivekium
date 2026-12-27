"""The answer shape of every JSON model call, for strict structured output (M2).

With `LLM_STRICT_JSON_SCHEMA` on, the router sends
`response_format: {"type": "json_schema", "json_schema": {...}}` instead of
`{"type": "json_object"}`, using the schema below for the call. Each schema was
written from the caller's own parser and prompt; the caller's validator still
runs and still decides what the answer MEANS (counts, ranges, grounding). A
schema only fixes the shape.

Keyed by schema name. A task with one JSON shape has a default
(`DEFAULT_SCHEMA_FOR_TASK`); a task with several shapes names its schema at the
call (`invoke_llm(..., schema=...)`).

STRICT WHERE IT CAN BE. OpenAI strict mode needs every object closed
(`additionalProperties: false`) with every property required (an optional field
is a nullable type). Three shapes are maps keyed by ids that change per call
(Miti's per-competency bands, V-HINT tagging and writing) and one has keys
that depend on which readings were assessed (V-HINT join and stay). Those are
sent as `strict: false` JSON schemas: still a schema, never `json_object`, and
the trace records `schema_mode` "json_schema" rather than "strict".
"""
from __future__ import annotations

from typing import Any


def _obj(properties: dict[str, Any]) -> dict[str, Any]:
    """A closed object with every property required, as strict mode needs."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_STR: dict[str, Any] = {"type": "string"}
_STR_OR_NULL: dict[str, Any] = {"type": ["string", "null"]}
_STRINGS: dict[str, Any] = {"type": "array", "items": _STR}
_VERDICT: dict[str, Any] = {"type": "string", "enum": ["strong", "some", "none"]}
_BANDS = ["strong", "solid", "partial", "weak", "absent", "contradicted"]
_SKILL_BUCKETS = ["must_have", "nice_to_have", "behavioural"]
_ROLE_OFFER_KEYS = ("growth", "scope", "pay_path", "manager_style", "learning", "location_flexibility")
_FROM_TEXT = _obj({"from": _STRINGS, "text": _STR})
_READING = _obj({"remark": _STR, "questions": _STRINGS})

#: {schema name: (schema, strict)}.
SCHEMAS: dict[str, tuple[dict[str, Any], bool]] = {
    # services/answer_classification.py, conversation_turn.
    "answer_classification": (_obj({
        "label": {"type": "string", "enum": ["substantive", "off_topic", "abusive", "injection"]},
        "confidence": _STR,
        "reason": _STR,
        "injection": {"type": "boolean"},
        "spans": {"type": "array", "items": _obj({"start": {"type": "integer"}, "end": {"type": "integer"}})},
    }), True),
    # services/assessment_conversation/writer.py, interview_question_writing:
    # the questions for one candidate, each with the sub-parameters it covers.
    "interview_question_set": (_obj({"questions": {"type": "array", "items": _obj({
        "question": _STR,
        "covers": _STRINGS,
        "kind": {"type": "string", "enum": ["past_experience", "work_situation", "business", "code_reading"]},
        "project": _STR,
        "code": _STR,
    })}}), True),
    # services/assessment_conversation/agent.study: the resume study, once.
    "interview_resume_study": (_obj({"needs": {"type": "array", "items": _obj({
        "id": _STR,
        "mark": {"type": "string", "enum": ["Shown", "Claimed", "Missing"]},
        "example": _STR,
    })}}), True),
    # services/assessment_conversation/agent.assess, interview_coverage: one
    # answer, read for every sub-parameter it touched.
    "interview_coverage_turn": (_obj({
        "items": {"type": "array", "items": _obj({
            "id": _STR,
            "mark": {"type": "string", "enum": ["Enough", "Partly"]},
            "missing": {"type": "array", "items": {"type": "string", "enum": [
                "example", "own_part", "why", "result", "how_it_helps"]}},
        })},
        "follow_up": _STR,
        "follow_up_for": _STR,
        "signal": {"type": "string", "enum": ["none", "asked_about_grades", "unwell_or_upset"]},
    }), True),
    "interview_rubric": (_obj({"rubric": _obj({
        "what_good_looks_like": _STR,
        "Highly Matching": _STR,
        "Matching": _STR,
        "Partly Matching": _STR,
        "Not Matching": _STR,
    })}), True),
    # The same rubric with observable criteria (CRITERION_RUBRICS on), on
    # rubric_writing: writer._rubric.
    "interview_rubric_criteria": (_obj({"rubric": _obj({
        "what_good_looks_like": _STR,
        "criteria": {"type": "array", "items": _obj({"shows": _STR, "probe": _STR})},
        "Highly Matching": _STR,
        "Matching": _STR,
        "Partly Matching": _STR,
        "Not Matching": _STR,
    })}), True),
    # writer._samples, rubric_writing: a weak and a strong sample answer.
    "interview_rubric_samples": (_obj({"weak": _STR, "strong": _STR}), True),
    # services/miti/items.py with CRITERION_RUBRICS on, answer_evaluation and
    # answer_adjudication: a band of the rubric and where inside it.
    "rubric_band_position": (_obj({
        "band": _STR, "position": {"type": "string", "enum": ["low", "mid", "high"]}, "reason": _STR,
    }), True),
    # items.py (criteria): one mark per
    # criterion id; ids the rubric does not use are null.
    "rubric_criteria_marks": (_obj({
        "criteria": _obj({key: {"anyOf": [_obj({
            "mark": {"type": "string", "enum": ["shown", "partly", "not_shown"]}, "quote": _STR,
        }), {"type": "null"}]} for key in "ABCDE"}),
        "company_need_quote": _STR,
        "reason": _STR,
    }), True),
    # services/assessment_formats/evaluation.py, answer_evaluation.
    "evidence_answer_evaluation": (_obj({
        "score": {"type": "integer"},
        "rubric_scores": _obj({
            "specificity": {"type": "number"},
            "ownership_clarity": {"type": "number"},
            "technical_depth": {"type": "number"},
            "coherence_with_resume": {"type": "number"},
            "honesty_markers": {"type": "number"},
        }),
        "reasoning": _STR,
        "citations": _STRINGS,
    }), True),
    # services/miti/items.py, answer_evaluation.
    "rubric_band_score": (_obj({"score": {"type": "integer"}, "band": _STR, "reason": _STR}), True),
    # services/miti/pipeline.py. `per_competency` is keyed by competency name.
    "dimension_evaluation": ({
        "type": "object",
        "properties": {
            "band": {"type": "string", "enum": _BANDS},
            "rationale": _STR,
            "insufficient_evidence": {"type": "boolean"},
            "evidence_refs": _STRINGS,
            "per_competency": {"type": "object", "additionalProperties": {"type": "string", "enum": _BANDS}},
        },
        "required": ["band", "rationale", "insufficient_evidence", "evidence_refs", "per_competency"],
        "additionalProperties": False,
    }, False),
    # services/bgv.py.
    "bgv_reply_fields": (_obj({
        "duration": _STR_OR_NULL,
        "exit_formalities": {"anyOf": [{"type": "boolean"}, {"type": "string"}, {"type": "null"}]},
        "compensation": _STR_OR_NULL,
        "noc": _STR_OR_NULL,
        "designation": _STR_OR_NULL,
        "reporting_manager": _STR_OR_NULL,
        "relieving_method": _STR_OR_NULL,
    }), True),
    # services/company_research.py.
    "company_profile_draft": (_obj({
        "about_company": _STR, "work_life": _STR, "benefits": _STR, "sources": _STRINGS,
    }), True),
    # services/gap_analysis.py.
    "gap_probes": (_obj({"probes": _STRINGS}), True),
    # services/hiring/sutra.py, skills_drafting.
    "sutra_skills_draft": (_obj({
        bucket: {"type": "array", "items": _obj({
            "name": _STR, "source": {"type": "string", "enum": ["jd", "company"]},
        })}
        for bucket in _SKILL_BUCKETS
    }), True),
    # services/hiring/sutra.py, assessment_context.
    "sutra_assessment_context": (_obj({
        "role_summary": _STR,
        "skills": {"type": "array", "items": _obj({
            "bucket": {"type": "string", "enum": _SKILL_BUCKETS},
            "name": _STR,
            "evidence_line": _STR,
            "priority": {"type": "integer"},
        })},
        "refused": {"type": "array", "items": _obj({
            "bucket": {"type": "string", "enum": _SKILL_BUCKETS}, "name": _STR,
        })},
    }), True),
    # services/jd_generation.generate_job_description.
    "jd_generation": (_obj({
        "description": _STR_OR_NULL,
        "reporting_to": _STR_OR_NULL,
        "role": _STR_OR_NULL,
        "responsibilities": _STRINGS,
        "accountabilities": _STRINGS,
        "education": _STR_OR_NULL,
        "skills": _STRINGS,
        "experience_years": {"type": ["integer", "null"]},
    }), True),
    # services/jd_generation.generate_jd_document: the four prose slots only;
    # every other part of the document is written by code.
    "jd_document_prose": (_obj({
        "description": _STR,
        "role": _STR,
        "responsibilities": _STRINGS,
        "accountabilities": _STRINGS,
    }), True),
    # services/leadership/draft.py (one shape for both scopes).
    "leadership_draft": (_obj({"goals": _STR, "requirements": _STR, "ideal_person": _STR}), True),
    # services/projects/ai_reasoning.py.
    "project_evidence": (_obj({
        "what_it_does": _STR,
        "capabilities": {"type": "array", "items": _obj({"capability": _STR, "evidence": _STRINGS})},
        "claim_assessments": {"type": "array", "items": _obj({
            "claim": _STR,
            "supporting_evidence": _STRINGS,
            "limiting_evidence": _STRINGS,
            "assessment": {"type": "string", "enum": [
                "strongly supported", "partially supported", "insufficient evidence",
                "not substantiated by available artifacts",
            ]},
        })},
        "synthesis": _STR,
        "meaningful_gaps": _STRINGS,
        "validation_areas": _STRINGS,
        "evidence_strength": {"type": "string", "enum": ["Strong", "Moderate", "Limited", "Insufficient"]},
    }), True),
    # services/resume_parsing.py, extraction.
    "resume_extraction": (_obj({
        "skills": _STRINGS,
        "total_experience_years": {"type": ["number", "null"]},
        "education": {"type": "array", "items": _obj({
            "degree": _STR_OR_NULL, "institution": _STR_OR_NULL, "year": {"type": ["integer", "null"]},
        })},
        "employment_history": {"type": "array", "items": _obj({
            "company": _STR_OR_NULL, "title": _STR_OR_NULL, "start": _STR_OR_NULL, "end": _STR_OR_NULL,
        })},
    }), True),
    # services/vhint/prose.py, report_synthesis; the schema name is the prompt's.
    # Tagging and writing are keyed by per-call ids.
    "vhint_tagging": ({
        "type": "object",
        "properties": {
            key: {"type": "object", "additionalProperties": _STR}
            for key in ("functional_alignment", "business_match", "performance_outcomes", "outcomes")
        },
    }, False),
    "vhint_writing": ({
        "type": "object",
        "properties": {
            "lines": {"type": "object", "additionalProperties": {
                "type": "object",
                "properties": {"finding": _STR, "points": {"type": "object", "additionalProperties": _STR}},
            }},
            "groups": {"type": "object", "additionalProperties": _STR},
            "remarks": _STR,
            "contradictions": {"type": "array", "items": {
                "type": "object", "properties": {"line": _STR, "text": _STR},
            }},
            "assumptions": _STRINGS,
            "probes": _STRINGS,
        },
    }, False),
    "vhint_overall": (_obj({
        "narrative": _STR,
        "strengths": {"type": "array", "items": _FROM_TEXT},
        "gaps": {"type": "array", "items": _FROM_TEXT},
        "focus": _STRINGS,
    }), True),
    # Only the assessed readings may be written, so neither key is required.
    "vhint_join_stay": ({
        "type": "object",
        "properties": {"joining": _READING, "stay": _READING},
        "additionalProperties": False,
    }, False),
    "vhint_outcomes": (_obj({
        "results": {"type": "array", "items": _obj({
            "measure": _STR,
            "definition": _STR,
            "how_checked": _STR,
            "result_type": {
                "type": "string", "enum": ["Number", "Amount", "Time", "Quality level", "Date"],
            },
            "importance": {"type": "string", "enum": ["High", "Medium", "Low"]},
        })},
        "capabilities": _STRINGS,
    }), True),
    # services/vhint/job_settings.ask_model_for_level.
    "vhint_job_level": (_obj({
        "level": {
            "type": "string",
            "enum": ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"],
        },
    }), True),
    "vhint_role_offer": (_obj({"role_offer": _obj({
        key: _obj({
            "level": {"type": "string", "enum": ["Offered", "Partly", "Not offered"]},
            "example": _STR_OR_NULL,
        })
        for key in _ROLE_OFFER_KEYS
    })}), True),
    # services/web_research.py.
    "bd_reach_evaluation": (_obj({"results": {"type": "array", "items": _obj({
        "job_title": _STR,
        "company": _STR,
        **{name: _STR_OR_NULL for name in (
            "city", "industry", "company_url", "job_url", "contact_name", "contact_role",
            "contact_email", "contact_phone", "contact_source_url",
        )},
        "confidence": _STR,
    })}}), True),
    # services/yukti/judge.py (both calls).
    "yukti_matching": (_obj({"results": {"type": "array", "items": _obj({
        "candidate": _STR,
        "skills": {"type": "array", "items": _obj({"skill": _STR, "verdict": _VERDICT, "quote": _STR})},
        "experience_level": _obj({"verdict": _VERDICT, "quote": _STR, "tag": _STR}),
        "role_fit": _obj({"verdict": _VERDICT, "quote": _STR, "tag": _STR}),
        "company_needs": {"type": "array", "items": _obj({
            "need": _STR, "verdict": _VERDICT, "quote": _STR, "tag": _STR,
        })},
    })}}), True),
}

#: The schema a task's JSON call uses when the caller names none. A task with
#: several JSON shapes names the other ones at the call.
DEFAULT_SCHEMA_FOR_TASK: dict[str, str] = {
    "conversation_turn": "answer_classification",
    # The writer's rubric call names "interview_rubric"; the resume study
    # names "interview_resume_study".
    "interview_question_writing": "interview_question_set",
    "interview_coverage": "interview_coverage_turn",
    # services/assessment_formats/evaluation.py names "evidence_answer_evaluation".
    "answer_evaluation": "rubric_band_score",
    # Both run only with CRITERION_RUBRICS on and name their schema at the call.
    "rubric_writing": "interview_rubric_criteria",
    "answer_adjudication": "rubric_band_position",
    "dimension_evaluation": "dimension_evaluation",
    "bgv_reply_extraction": "bgv_reply_fields",
    "company_profile_research": "company_profile_draft",
    "gap_probe_writing": "gap_probes",
    "skills_drafting": "sutra_skills_draft",
    "assessment_context": "sutra_assessment_context",
    "jd_generation": "jd_generation",
    "leadership_draft": "leadership_draft",
    "project_evidence": "project_evidence",
    "extraction": "resume_extraction",
    "bd_reach_evaluate": "bd_reach_evaluation",
    "yukti_matching": "yukti_matching",
}

#: `schema_mode` values recorded on a model-call trace.
MODE_TEXT = "text"
MODE_JSON_OBJECT = "json_object"
MODE_JSON_SCHEMA = "json_schema"
MODE_STRICT = "strict"


def schema_name_for(task_type: str, schema: str | None) -> str:
    """The schema a JSON call uses. Raises when there is none: a JSON task
    without a schema would silently fall back to `json_object`."""
    name = schema or DEFAULT_SCHEMA_FOR_TASK.get(task_type)
    if name is None or name not in SCHEMAS:
        raise ValueError(
            f"No output schema for task_type={task_type!r} schema={schema!r}; add "
            f"one to config/output_schemas.py or name it at the call"
        )
    return name


def json_schema_format(name: str) -> tuple[dict[str, Any], str]:
    """The `response_format` for one schema, and the trace's `schema_mode`."""
    body, strict = SCHEMAS[name]
    return (
        {"type": "json_schema", "json_schema": {"name": name, "strict": strict, "schema": body}},
        MODE_STRICT if strict else MODE_JSON_SCHEMA,
    )
