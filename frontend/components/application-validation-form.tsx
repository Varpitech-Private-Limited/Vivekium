"use client";

// The per-job questions on the application (spec section 7, owner 2026-12-21).
//
// Pay, notice period, joining date and the documents a candidate holds are
// answered once on My Profile and copied onto each application by the server.
// What is left here is what belongs to THIS job, such as "Why does this role
// interest you?". The list is served by the backend
// (`apply-context.application_fields`), so the form and the report's
// Validation section cannot drift apart.

import * as React from "react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

export interface ValidationFieldSpec {
  key: string;
  label: string;
  type: "text" | "date" | "textarea" | string;
  placeholder?: string;
}

export type ValidationValues = Record<string, string>;

/** Mirrors `application_validation.ROLE_INTEREST_MIN_CHARS` on the server. */
export const ROLE_INTEREST_MIN_CHARS = 30;

/** Which fields are still unanswered, by label. Mirrors the server's check so
 *  the candidate is told before submitting rather than after. */
export function missingValidationFields(
  fields: ValidationFieldSpec[],
  values: ValidationValues
): string[] {
  const missing = fields
    .filter((field) => !(values[field.key] ?? "").trim())
    .map((field) => field.label);
  const interest = (values.role_interest ?? "").trim();
  if (interest && interest.length < ROLE_INTEREST_MIN_CHARS) {
    missing.push("Why does this role interest you? (please write at least a sentence)");
  }
  return missing;
}

export function ApplicationValidationForm({
  fields,
  values,
  onChange,
  disabled,
}: {
  fields: ValidationFieldSpec[];
  values: ValidationValues;
  onChange: (next: ValidationValues) => void;
  disabled?: boolean;
}) {
  if (fields.length === 0) return null;
  const set = (key: string, value: string) => onChange({ ...values, [key]: value });

  return (
    <section className="space-y-4" aria-label="Questions for this role">
      {fields.map((field) => {
        const id = `validation-${field.key}`;
        const common = {
          id,
          required: true,
          disabled,
          placeholder: field.placeholder,
          value: values[field.key] ?? "",
        };
        return (
          <div key={field.key} className="space-y-1.5">
            <Label htmlFor={id}>
              {field.label}
              <span aria-hidden className="ml-0.5">
                *
              </span>
            </Label>
            {field.type === "textarea" ? (
              <Textarea
                {...common}
                rows={5}
                onChange={(event) => set(field.key, event.target.value)}
              />
            ) : (
              <Input
                {...common}
                type={field.type === "date" ? "date" : "text"}
                onChange={(event) => set(field.key, event.target.value)}
              />
            )}
          </div>
        );
      })}
    </section>
  );
}
