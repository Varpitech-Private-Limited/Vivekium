"use client";

// A coding question of the paper: a language and the editor. The code is read
// by a reviewer and never run, so there is nothing here to run it with.
//
// One draft per language for as long as the question is on screen: looking at
// another language never loses what was written in the first. Only the
// language on screen is the answer.

import * as React from "react";

import { CodeEditor } from "@/components/assessment/code-editor";
import { Paragraphs } from "@/components/assessment/paper-text";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { isCodingAnswer, languageLabel } from "@/lib/assessment/answers";
import type { AnswerPayload, ProctoringFieldHooks } from "@/lib/assessment/contracts";
import type { PaperCodingPayload } from "@/lib/assessment/paper";

export const REVIEWED_NOT_RUN =
  "Your code is read and reviewed. It is not run, so a small slip in syntax matters less than a clear, correct approach.";

export function PaperCodingAnswer({
  payload,
  value,
  onChange,
  disabled,
  fieldHooks,
}: {
  payload: PaperCodingPayload;
  value: AnswerPayload | null;
  onChange: (next: AnswerPayload) => void;
  disabled: boolean;
  fieldHooks: ProctoringFieldHooks;
}) {
  const current = isCodingAnswer(value)
    ? value
    : { language: payload.language, code: payload.starter_code };
  const drafts = React.useRef(new Map<string, string>());

  const choose = (language: string) => {
    drafts.current.set(current.language, current.code);
    const starter = language === payload.language ? payload.starter_code : "";
    onChange({ language, code: drafts.current.get(language) ?? starter });
  };

  return (
    <div className="space-y-4">
      {payload.constraints.trim() ? (
        <div>
          <h3 className="text-label font-sans">What it must do</h3>
          <Paragraphs text={payload.constraints} className="mt-1 text-sm" />
        </div>
      ) : null}
      <p className="text-sm">{REVIEWED_NOT_RUN}</p>
      <div className="flex flex-wrap items-center gap-3">
        <Label htmlFor="paper-language">Language</Label>
        <Select value={current.language} onValueChange={choose} disabled={disabled}>
          <SelectTrigger id="paper-language" className="w-52">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {payload.language_options.map((language) => (
              <SelectItem key={language} value={language}>
                {languageLabel(language)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <CodeEditor
        value={current.code}
        language={current.language}
        onChange={(code) => {
          // The editor reports a programmatic change too; that is no edit.
          if (code !== current.code) onChange({ language: current.language, code });
        }}
        disabled={disabled}
        fieldHooks={fieldHooks}
        ariaLabel={`Your code in ${languageLabel(current.language)}`}
        height="clamp(18rem, 48vh, 32rem)"
      />
    </div>
  );
}
