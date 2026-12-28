"use client";

// The five agreed results (build document 2026-12-27, section 3): what the
// company measures this job by, from its KRAs, KPIs, OKRs or appraisal sheet,
// or recommended by our agents. Each needs a measure, its definition, how it is
// checked, a result type that can be checked, a target the company sets and its
// importance. The company confirms exactly five; publish waits for it. The
// server enforces every rule; this form only collects.
import * as React from "react";

import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { AgreedResult } from "./types";

export const RESULT_COUNT = 5;
const RESULT_TYPES = ["Number", "Amount", "Time", "Quality level", "Date"];
const IMPORTANCE = ["High", "Medium", "Low"];
const ORDINAL = ["one", "two", "three", "four", "five"];
const SELECT = "mt-1 block h-10 w-full rounded-md border border-input bg-background px-3 text-sm";

export type ResultDraft = Required<Omit<AgreedResult, "id" | "source">>;

const EMPTY: ResultDraft = {
  text: "", definition: "", how_checked: "", result_type: "", target: "", importance: "",
};

export const resultDrafts = (outcomes: AgreedResult[]): ResultDraft[] =>
  Array.from({ length: RESULT_COUNT }, (_, index) => {
    const given = outcomes[index] ?? {};
    return Object.fromEntries(
      Object.keys(EMPTY).map((key) => [key, String(given[key as keyof AgreedResult] ?? "").trim()]),
    ) as ResultDraft;
  });

/** The PUT body's results: rows with a measure, their source kept while unchanged. */
export function resultsBody(drafts: ResultDraft[], saved: AgreedResult[]) {
  return drafts
    .map((draft, index) => {
      const trimmed = Object.fromEntries(
        Object.entries(draft).map(([key, value]) => [key, value.trim()]),
      ) as ResultDraft;
      const before = saved[index];
      const same = before && (Object.keys(EMPTY) as (keyof ResultDraft)[]).every(
        (key) => String(before[key] ?? "").trim() === trimmed[key],
      );
      return { ...trimmed, source: same ? before.source ?? "edited" : "edited" };
    })
    .filter((result) => result.text);
}

export function AgreedResultsFields({
  drafts,
  onChange,
  canEdit,
  resultTypes = RESULT_TYPES,
  importance = IMPORTANCE,
}: {
  drafts: ResultDraft[];
  onChange: (next: ResultDraft[]) => void;
  canEdit: boolean;
  resultTypes?: string[];
  importance?: string[];
}) {
  const set = (index: number, key: keyof ResultDraft, value: string) =>
    onChange(drafts.map((draft, at) => (at === index ? { ...draft, [key]: value } : draft)));
  return (
    <ol className="space-y-3">
      {drafts.map((draft, index) => {
        const name = `Agreed result ${ORDINAL[index]}`;
        return (
          <li key={index} className="space-y-2 rounded-md border p-3">
            <p className="text-sm font-semibold">{name}</p>
            <label className="block text-sm font-medium">
              Measure
              <Input
                aria-label={`${name}: measure`}
                disabled={!canEdit}
                value={draft.text}
                onChange={(event) => set(index, "text", event.target.value)}
              />
            </label>
            <div className="grid gap-2 sm:grid-cols-2">
              <label className="block text-sm font-medium">
                Definition
                <Textarea
                  aria-label={`${name}: definition`}
                  rows={2}
                  disabled={!canEdit}
                  value={draft.definition}
                  onChange={(event) => set(index, "definition", event.target.value)}
                />
              </label>
              <label className="block text-sm font-medium">
                How it is checked
                <Textarea
                  aria-label={`${name}: how it is checked`}
                  rows={2}
                  disabled={!canEdit}
                  value={draft.how_checked}
                  onChange={(event) => set(index, "how_checked", event.target.value)}
                />
              </label>
            </div>
            <div className="grid gap-2 sm:grid-cols-3">
              <label className="block text-sm font-medium">
                Result type
                <select
                  aria-label={`${name}: result type`}
                  className={SELECT}
                  disabled={!canEdit}
                  value={draft.result_type}
                  onChange={(event) => set(index, "result_type", event.target.value)}
                >
                  <option value="">Not set</option>
                  {resultTypes.map((type) => (
                    <option key={type}>{type}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm font-medium">
                Target (set by the company)
                <Input
                  aria-label={`${name}: target`}
                  disabled={!canEdit}
                  value={draft.target}
                  onChange={(event) => set(index, "target", event.target.value)}
                />
              </label>
              <label className="block text-sm font-medium">
                Importance
                <select
                  aria-label={`${name}: importance`}
                  className={SELECT}
                  disabled={!canEdit}
                  value={draft.importance}
                  onChange={(event) => set(index, "importance", event.target.value)}
                >
                  <option value="">Not set</option>
                  {importance.map((level) => (
                    <option key={level}>{level}</option>
                  ))}
                </select>
              </label>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
