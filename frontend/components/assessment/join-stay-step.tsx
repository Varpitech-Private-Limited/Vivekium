"use client";

// The Join and Stay questions (build document section 6): about twelve, one at
// a time, each a choice and one short explanation, each skippable. Before a
// private question the candidate reads that the employer sees only the topic.
// The server never sends the employer's side, so nothing here can show it.

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { apiPost, apiPut } from "@/lib/api";

export interface JoinStayQuestion {
  key: string;
  part: "join" | "stay";
  text: string;
  options: string[];
  /** How many options may be chosen; more than one keeps the order chosen. */
  pick: number;
  ordered: boolean;
  private: boolean;
  /** Read before the question when the employer will not see the words. */
  notice: string | null;
  employer_sees: string;
  checks: string[];
}

export interface JoinStay {
  intro: string;
  questions: JoinStayQuestion[];
  answers: Record<string, unknown>;
  finished: boolean;
  due: boolean;
}

/** The server refuses more; the field stops the candidate first. */
const EXPLAIN_MAX_CHARS = 400;
const PART: Record<JoinStayQuestion["part"], string> = { join: "About joining", stay: "About staying" };

export function JoinStayStep({
  linkId,
  data,
  onDone,
}: {
  linkId: string;
  data: JoinStay;
  onDone: () => void;
}) {
  const base = `/api/v2/assessments/conversations/links/${linkId}/join-stay`;
  // A reload resumes at the first question with neither an answer nor a skip.
  const [index, setIndex] = React.useState(() => {
    const first = data.questions.findIndex((q) => !(q.key in data.answers));
    return first < 0 ? data.questions.length : first;
  });
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const headingRef = React.useRef<HTMLHeadingElement>(null);
  const question = data.questions[index];

  // Keyboard and screen reader users land on each new question.
  React.useEffect(() => {
    headingRef.current?.focus();
  }, [index]);

  async function run(request: () => Promise<unknown>, then: () => void) {
    setBusy(true);
    setError(null);
    try {
      await request();
      then();
    } catch (failure: unknown) {
      setError(failure instanceof Error ? failure.message : "Your answer could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  const save = (answer: object | null) =>
    void run(
      () => apiPut(base, { key: question.key, answer }),
      () => setIndex((current) => current + 1)
    );

  return (
    <div className="mx-auto max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle>Join and Stay</CardTitle>
          <p className="text-sm">{data.intro}</p>
        </CardHeader>
        <CardContent className="space-y-4">
          {question ? (
            <>
              <p className="text-sm font-medium">{PART[question.part]}</p>
              {question.notice ? (
                <p className="rounded-md border border-border p-3 text-sm" id="join-stay-notice">
                  {question.notice}
                </p>
              ) : null}
              <h2 ref={headingRef} tabIndex={-1} id="join-stay-question" className="text-base">
                {question.text}
              </h2>
              <AnswerForm key={question.key} question={question} busy={busy} onSave={save} />
            </>
          ) : (
            <>
              <h2 ref={headingRef} tabIndex={-1} className="text-base">
                That was the last question.
              </h2>
              <Button
                size="lg"
                disabled={busy}
                onClick={() => void run(() => apiPost(`${base}/finish`), onDone)}
              >
                Finish and continue
              </Button>
            </>
          )}
          {error ? (
            // The step is optional: a failing save must never trap the candidate.
            <div className="space-y-2">
              <p role="alert" className="text-sm font-medium">
                {error}
              </p>
              <Button variant="outline" disabled={busy} onClick={onDone}>
                Continue to the assessment
              </Button>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}

function AnswerForm({
  question,
  busy,
  onSave,
}: {
  question: JoinStayQuestion;
  busy: boolean;
  onSave: (answer: object | null) => void;
}) {
  const [chosen, setChosen] = React.useState<string[]>([]);
  const [explanation, setExplanation] = React.useState("");
  const one = question.pick === 1;

  const toggle = (option: string) =>
    setChosen((current) =>
      one
        ? [option]
        : current.includes(option)
          ? current.filter((item) => item !== option)
          : current.length < question.pick
            ? [...current, option]
            : current
    );

  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        onSave({ choices: chosen, explanation: explanation.trim() || null });
      }}
    >
      <fieldset className="space-y-2" aria-labelledby="join-stay-question" aria-describedby={question.notice ? "join-stay-notice" : undefined}>
        {!one ? (
          <p className="text-sm">
            Choose up to {question.pick}
            {question.ordered ? ", in order." : "."}
          </p>
        ) : null}
        {question.options.map((option) => {
          const at = chosen.indexOf(option);
          return (
            <label key={option} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
              <input
                type={one ? "radio" : "checkbox"}
                name={question.key}
                className="h-4 w-4 shrink-0"
                checked={at >= 0}
                disabled={!one && at < 0 && chosen.length >= question.pick}
                onChange={() => toggle(option)}
              />
              {option}
              {question.ordered && at >= 0 ? <span className="text-sm font-medium">({at + 1})</span> : null}
            </label>
          );
        })}
      </fieldset>
      <label className="block space-y-1 text-sm font-medium">
        One short explanation (optional)
        <Textarea
          rows={2}
          maxLength={EXPLAIN_MAX_CHARS}
          value={explanation}
          onChange={(event) => setExplanation(event.target.value)}
        />
      </label>
      <div className="flex flex-wrap gap-3">
        <Button type="submit" size="lg" disabled={busy || chosen.length === 0}>
          Save and continue
        </Button>
        <Button type="button" size="lg" variant="outline" disabled={busy} onClick={() => onSave(null)}>
          Skip this question
        </Button>
      </div>
    </form>
  );
}
