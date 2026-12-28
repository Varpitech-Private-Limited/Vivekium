"""Writes frontend/lib/demo-backend/handlers/intelligence-dictionary.ts from the backend's own tables.

Run after a change to the Intelligence Dashboard's measures, from the repository root:
    backend/.venv/Scripts/python frontend/scripts/gen-demo-intelligence-dictionary.py
"""
import json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
from app.services import intelligence_config as c, intelligence_dictionary as d, intelligence_cost as k, hiring_pipeline as h

def js(value):
    return json.dumps(value, ensure_ascii=False, indent=None)

sections = [dict(key=s.key, number=s.number, title=s.title, question=s.question) for s in d.SECTIONS]
metrics = []
for m in d.METRICS.values():
    metrics.append(dict(
        id=m.id, section=m.section, title=m.title, unit=m.unit, definition=m.definition, purpose=m.purpose,
        formula=m.formula, inputs=[dict(label=i.label, source=i.source, entered_by=i.entered_by, kind=i.kind) for i in m.inputs],
        rules=list(m.rules), shape=m.shape, segment=m.segment, empty=m.empty, empty_reason=m.empty_reason,
        words=list(m.words), needs=list(m.needs), status=m.status or None, reason=m.reason or None,
        missing_label=m.missing_label or None, relation=m.relation or None, measurable=m.measurable,
        total=m.total or None,
    ))
kinds = []
for kind in c.KINDS.values():
    kinds.append(dict(
        kind=kind.kind, label=kind.label, description=kind.description,
        fields=[f.out() for f in c.fields_of(kind)], period_required=kind.period_required,
        missing_reason=kind.missing_reason, scope=list(kind.scope),
        unlocks=[d.METRICS[x].title for x in kind.unlocks],
    ))
expense_fields = [f.out() for f in k.FIELDS]

out = [
    "// Generated from the backend's own tables (intelligence_dictionary, intelligence_config,",
    "// intelligence_cost, hiring_pipeline), so the demo names and explains every measure exactly",
    "// as the product does. Data only. Regenerate rather than edit by hand.",
    'import type { FormFieldSpec } from "@/lib/schema-form";',
    "",
    "export interface DictInput { label: string; source: string; entered_by: string; kind: string | null }",
    "export interface DictMetric {",
    "  id: string; section: string; title: string; unit: \"count\" | \"percent\" | \"days\" | \"hours\" | \"money\" | \"words\";",
    "  definition: string; purpose: string; formula: string; inputs: DictInput[]; rules: string[];",
    "  shape: string; segment: string; empty: string; empty_reason: string; words: string[]; needs: string[];",
    "  status: string | null; reason: string | null; missing_label: string | null; relation: string | null; measurable: boolean;",
    "  total: string | null;",
    "}",
    "export interface DictKind { kind: string; label: string; description: string; fields: FormFieldSpec[]; period_required: boolean; missing_reason: string; scope: string[]; unlocks: string[] }",
    "",
    f"export const CALCULATION_VERSION = {js(d.CALCULATION_VERSION)};",
    f"export const SECTIONS: {{ key: string; number: number; title: string; question: string }}[] = {js(sections)};",
    f"export const METRICS: DictMetric[] = {json.dumps(metrics, ensure_ascii=False, indent=1)};",
    f"export const KINDS: DictKind[] = {json.dumps(kinds, ensure_ascii=False, indent=1)} as DictKind[];",
    f"export const EXPENSE_FIELDS: FormFieldSpec[] = {json.dumps(expense_fields, ensure_ascii=False, indent=1)} as FormFieldSpec[];",
    f"export const EXPENSE_KINDS: Record<string, string> = {js(k.KINDS)};",
    f"export const EXPENSE_CATEGORIES: Record<string, string> = {js(k.CATEGORIES)};",
    f"export const CHANNELS: Record<string, string> = {js(c.CHANNELS)};",
    f"export const ACTION_TYPES: Record<string, string> = {js(c.ACTION_TYPES)};",
    f"export const ALLOCATION_METHODS: Record<string, string> = {js(c.ALLOCATION_METHODS)};",
    f"export const DEFAULT_PRIORITIES: string[] = {js(list(c.DEFAULT_PRIORITIES))};",
    f"export const PIPELINE_ORDER: string[] = {js(list(h.PIPELINE_ORDER))};",
    f"export const STAGE_LABELS: Record<string, string> = {js(h.STAGE_LABELS)};",
    "",
]
text = "\n".join(out)
assert "\u2014" not in text, "em dash in generated text"
open(REPO / "frontend/lib/demo-backend/handlers/intelligence-dictionary.ts", "w", encoding="utf-8", newline="\n").write(text)
print(len(text))
