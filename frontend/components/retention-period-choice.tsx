"use client";

// How long a company may keep the records (owner, 2026-12-29). The question,
// the three answers and the note are the server's words; nothing is chosen in
// advance. Used on the Privacy Consent page and before the assessment starts.

import * as React from "react";

import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { RetentionPeriodValue, RetentionPeriods } from "@/lib/types";

export function RetentionPeriodChoice({
  id,
  data,
  value,
  disabled,
  onChange,
}: {
  /** Unique on the page, for the radio ids. */
  id: string;
  data: Pick<RetentionPeriods, "question" | "options">;
  value: RetentionPeriodValue | null;
  disabled?: boolean;
  onChange: (value: RetentionPeriodValue) => void;
}) {
  return (
    <RadioGroup
      aria-label={data.question}
      className="flex flex-wrap gap-5"
      value={value ?? ""}
      disabled={disabled}
      onValueChange={(next) => onChange(next as RetentionPeriodValue)}
    >
      {data.options.map((option) => (
        <div key={option.value} className="flex items-center gap-2">
          <RadioGroupItem id={`${id}-${option.value}`} value={option.value} />
          <Label htmlFor={`${id}-${option.value}`}>{option.label}</Label>
        </div>
      ))}
    </RadioGroup>
  );
}
