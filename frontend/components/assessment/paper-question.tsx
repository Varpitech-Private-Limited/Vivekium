"use client";

// One question of the paper, with the situation it belongs to when it is part
// of a case. The situation stays in view: beside the question on a wide
// screen, above it on a narrow one.

import * as React from "react";
import { Lock } from "lucide-react";

import { McqMultiAnswer } from "@/components/assessment/mcq-multi-answer";
import { McqSingleAnswer } from "@/components/assessment/mcq-single-answer";
import { PaperCodingAnswer } from "@/components/assessment/paper-coding-answer";
import { CodeBlock, Paragraphs } from "@/components/assessment/paper-text";
import type { AnswerPayload, AutosaveState, ProctoringFieldHooks } from "@/lib/assessment/contracts";
import {
  isCodingQuestion,
  type PaperCase,
  type PaperChoicePayload,
  type PaperQuestion as Question,
} from "@/lib/assessment/paper";

export const ONE_CORRECT = "One answer is correct. Choose one.";
export const ONE_BEST = "Choose the one answer you judge best.";

/** The bar of parts: done, this one, and the ones still locked. */
function CaseParts({ part, parts }: { part: number; parts: number }) {
  const later = parts - part;
  return (
    <div>
      <p className="text-sm font-medium">
        Part {part} of {parts}
      </p>
      <div aria-hidden="true" className="mt-2 flex gap-1">
        {Array.from({ length: parts }, (_, index) => (
          <span
            key={index}
            className={`h-1 w-8 rounded-full ${index < part ? "bg-primary" : "bg-border"}`}
          />
        ))}
      </div>
      <p className="mt-2 flex items-start gap-2 text-sm">
        {later > 0 ? (
          <>
            <Lock className="mt-1 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {later === 1
              ? "The next part opens when you submit this one."
              : `The next ${later} parts are locked. Each opens when you submit the one before it.`}
          </>
        ) : (
          "This is the last part of the case."
        )}
      </p>
    </div>
  );
}

function Situation({ item }: { item: PaperCase }) {
  return (
    <section
      aria-label={`Situation: ${item.title}`}
      className="rounded-xl border border-border bg-surface p-5 xl:sticky xl:top-40 xl:max-h-[calc(100vh-14rem-var(--demo-bar,0px))] xl:overflow-y-auto"
    >
      <h3 className="text-subheading">{item.title}</h3>
      <Paragraphs text={item.situation} className="mt-3 text-body" />
      {item.parts > 1 ? (
        <div className="mt-5 border-t border-border pt-4">
          <CaseParts part={item.part} parts={item.parts} />
        </div>
      ) : null}
    </section>
  );
}

export function PaperQuestion({
  question,
  value,
  onChange,
  disabled,
  autosave,
  fieldHooks,
  headingRef,
  children,
}: {
  question: Question;
  value: AnswerPayload | null;
  onChange: (next: AnswerPayload) => void;
  disabled: boolean;
  autosave: AutosaveState;
  fieldHooks: ProctoringFieldHooks;
  headingRef: React.Ref<HTMLHeadingElement>;
  /** The actions, under the answer. */
  children: React.ReactNode;
}) {
  const answerProps = {
    // The choice components read only the id and the options.
    question: {
      id: question.id,
      question_type: question.type === "mcq_multi" ? ("mcq_multi" as const) : ("mcq_single" as const),
      payload: question.payload as PaperChoicePayload,
      time_allocation_seconds: 0,
    },
    prompt: question.prompt,
    value,
    onChange,
    disabled,
    autosave,
    fieldHooks,
    onSubmitShortcut: () => undefined,
  };
  const code = isCodingQuestion(question) ? null : (question.payload as PaperChoicePayload).code;

  const body = (
    <div className="min-w-0">
      <h2
        ref={headingRef}
        tabIndex={-1}
        className="scroll-mt-40 text-heading outline-none"
      >
        Question {question.number}
      </h2>
      <Paragraphs text={question.prompt} className="mt-3 text-base" />
      {code ? (
        <div className="mt-5">
          <CodeBlock language={code.language} text={code.text} />
        </div>
      ) : null}
      <div className="mt-6">
        {isCodingQuestion(question) ? (
          <PaperCodingAnswer
            payload={question.payload}
            value={value}
            onChange={onChange}
            disabled={disabled}
            fieldHooks={fieldHooks}
          />
        ) : question.type === "mcq_multi" ? (
          <McqMultiAnswer {...answerProps} />
        ) : (
          <>
            <p className="mb-2 text-sm font-medium">
              {question.type === "case_single" ? ONE_BEST : ONE_CORRECT}
            </p>
            <McqSingleAnswer {...answerProps} />
          </>
        )}
      </div>
      {children}
    </div>
  );

  if (!question.case) return <div className={isCodingQuestion(question) ? "max-w-5xl" : "max-w-3xl"}>{body}</div>;
  return (
    <div className="grid items-start gap-8 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] xl:gap-10">
      <Situation item={question.case} />
      {body}
    </div>
  );
}
