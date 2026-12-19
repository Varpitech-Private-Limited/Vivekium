"use client";

// One invited leader's page. PUBLIC BY TOKEN: the link from the email is the
// whole sign-in, so the page shows that leader's own questions and answers and
// nothing about anybody else's.
//
// What is written is saved as a draft while they type and reaches the company
// only when they press Send. They may open the link again and send a changed
// answer until the company confirms the role; the server decides when that is.

import * as React from "react";
import { useParams } from "next/navigation";
import { Check, Plus, Trash2 } from "lucide-react";

import { Logo } from "@/components/brand";
import { ErrorState, Field, InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api, apiGet, ApiError } from "@/lib/api";

interface ExpectedResult {
  outcome: string;
  measure: string;
}

type TextTopic =
  | "business_direction"
  | "function_mandate"
  | "leadership_expectations"
  | "judged_on";

type Answers = Record<TextTopic, string> & { expected_results: ExpectedResult[] };

export interface LeaderInputView {
  name: string;
  leader_type: string;
  company_name: string;
  job_title: string;
  due_at: string;
  submitted_at: string | null;
  has_unsent_changes: boolean;
  role_confirmed: boolean;
  questions: { topic: TextTopic | "expected_results"; label: string; question: string }[];
  answers: Answers;
}

const AUTOSAVE_MS = 1200;
/** The server's own bounds, checked here first so a short answer is caught
 *  beside its question. The server checks again. */
const MIN_ANSWER = 10;
const MAX_ANSWER = 2000;
const MAX_RESULT = 200;
const MAX_RESULTS = 5;
const EMPTY_RESULT: ExpectedResult = { outcome: "", measure: "" };

function problems(view: LeaderInputView, answers: Answers): Record<string, string> {
  const found: Record<string, string> = {};
  for (const { topic } of view.questions) {
    if (topic === "expected_results") {
      const rows = filled(answers).expected_results;
      if (rows.length === 0) found[topic] = "Add at least one expected result.";
      else if (rows.some((r) => r.outcome.trim().length < 3 || !r.measure.trim())) {
        found[topic] = "Give each result and how you will know it has been reached.";
      }
    } else if (answers[topic].trim().length < MIN_ANSWER) {
      found[topic] = "Please write a little more.";
    }
  }
  return found;
}

/** The answers without result rows nobody wrote in. */
function filled(answers: Answers): Answers {
  return {
    ...answers,
    expected_results: answers.expected_results.filter((r) => r.outcome.trim() || r.measure.trim()),
  };
}

function day(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export default function LeaderInputPage() {
  const { token } = useParams<{ token: string }>();
  const path = `/leader-inputs/${token}`;
  const [view, setView] = React.useState<LeaderInputView | null>(null);
  const [answers, setAnswers] = React.useState<Answers | null>(null);
  const [closed, setClosed] = React.useState<string | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [saveState, setSaveState] = React.useState<"idle" | "saving" | "saved" | "failed">("idle");
  const [sending, setSending] = React.useState(false);
  const [sent, setSent] = React.useState(false);
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const [failure, setFailure] = React.useState<string | null>(null);
  const timer = React.useRef<number | undefined>(undefined);
  const saving = React.useRef<AbortController | null>(null);

  const accept = (next: LeaderInputView) => {
    setView(next);
    const rows = next.answers.expected_results;
    setAnswers({ ...next.answers, expected_results: rows.length ? rows : [EMPTY_RESULT] });
  };

  /** A link that stopped working, in the server's sentence; else false. */
  const ended = React.useCallback((error: unknown): boolean => {
    if (error instanceof ApiError && (error.status === 410 || error.status === 404)) {
      setClosed(error.message);
      return true;
    }
    return false;
  }, []);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      accept(await apiGet<LeaderInputView>(path));
    } catch (error) {
      if (!ended(error)) {
        setLoadError(error instanceof Error ? error.message : "Please try again.");
      }
    }
  }, [path, ended]);

  React.useEffect(() => {
    void load();
    return () => window.clearTimeout(timer.current);
  }, [load]);

  const put = (body: Answers, submit: boolean, signal?: AbortSignal) =>
    api<LeaderInputView>(path, { method: "PUT", body: { answers: filled(body), submit }, signal });

  const autosave = async (body: Answers) => {
    // The newest text wins: an older save still in flight is dropped.
    saving.current?.abort();
    const controller = new AbortController();
    saving.current = controller;
    setSaveState("saving");
    try {
      await put(body, false, controller.signal);
      setSaveState("saved");
    } catch (error) {
      if (controller.signal.aborted) return;
      if (ended(error)) return;
      setSaveState("failed");
      if (error instanceof ApiError && error.status === 409) setFailure(error.message);
    }
  };

  const change = (next: Answers) => {
    setAnswers(next);
    setSent(false);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => void autosave(next), AUTOSAVE_MS);
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!view || !answers) return;
    const found = problems(view, answers);
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first) {
      document.getElementById(first)?.focus();
      return;
    }
    window.clearTimeout(timer.current);
    saving.current?.abort();
    setSending(true);
    setFailure(null);
    try {
      accept(await put(answers, true));
      setSaveState("idle");
      setSent(true);
      window.scrollTo?.({ top: 0 });
    } catch (error) {
      if (!ended(error)) {
        setFailure(error instanceof Error ? error.message : "Please try again.");
      }
    } finally {
      setSending(false);
    }
  };

  const setResult = (index: number, part: Partial<ExpectedResult>) => {
    if (!answers) return;
    change({
      ...answers,
      expected_results: answers.expected_results.map((row, i) =>
        i === index ? { ...row, ...part } : row
      ),
    });
  };

  return (
    <main className="mx-auto min-h-screen w-full max-w-2xl px-5 py-8 sm:py-12">
      <div className="mb-8">
        <Logo variant="full" height={32} href="/" />
      </div>
      {view ? null : <h1 className="sr-only">Questions about a role</h1>}

      {closed ? (
        <ErrorState title="This link cannot be used" description={closed} />
      ) : loadError ? (
        <ErrorState
          title="Your questions could not be loaded"
          description={loadError}
          action={
            <Button variant="outline" onClick={() => void load()}>
              Try again
            </Button>
          }
        />
      ) : !view || !answers ? (
        <LoadingRows rows={5} label="Loading your questions" />
      ) : (
        <form onSubmit={(event) => void submit(event)} noValidate className="space-y-8">
          <header className="space-y-3">
            <h1 className="text-title-sm">
              {view.job_title} at {view.company_name}
            </h1>
            <p>
              Hello {view.name}. {view.company_name} would like to know what this role is for
              before any candidate hears about it. Your answers go to the hiring team, and the
              assessment questions are written from what the company confirms.
            </p>
            {view.role_confirmed ? (
              <p role="status" className="font-medium">
                The role is confirmed, so answers are closed. Thank you for yours.
              </p>
            ) : sent ? (
              <p role="status" className="flex items-start gap-2 font-medium">
                <Check className="mt-1 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                Your answers are sent. You can change them here until the role is confirmed.
              </p>
            ) : view.submitted_at ? (
              <p role="status">
                You sent your answers on {day(view.submitted_at)}. You can change them and send
                them again until the role is confirmed.
                {view.has_unsent_changes ? " You have changes you have not sent yet." : ""}
              </p>
            ) : (
              <p>Please answer by {day(view.due_at)}.</p>
            )}
          </header>

          <fieldset disabled={view.role_confirmed || sending} className="space-y-8">
            <legend className="sr-only">Your answers</legend>
            {view.questions.map(({ topic, label, question }) =>
              topic === "expected_results" ? (
                <section key={topic} aria-labelledby="results-heading" className="space-y-3">
                  <h2 id="results-heading" className="text-label font-medium">
                    {label}
                  </h2>
                  <p>{question}</p>
                  {answers.expected_results.map((row, index) => (
                    <div key={index} className="space-y-3 rounded-xl border border-border p-4">
                      <Field label="Result" htmlFor={index === 0 ? topic : `result-${index}`}>
                        <Input
                          id={index === 0 ? topic : `result-${index}`}
                          maxLength={MAX_RESULT}
                          value={row.outcome}
                          onChange={(event) => setResult(index, { outcome: event.target.value })}
                        />
                      </Field>
                      <Field label="How you will know" htmlFor={`measure-${index}`}>
                        <Input
                          id={`measure-${index}`}
                          maxLength={MAX_RESULT}
                          value={row.measure}
                          onChange={(event) => setResult(index, { measure: event.target.value })}
                        />
                      </Field>
                      {answers.expected_results.length > 1 ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          className="gap-1.5"
                          aria-label={`Remove result ${index + 1}`}
                          onClick={() =>
                            change({
                              ...answers,
                              expected_results: answers.expected_results.filter(
                                (_, i) => i !== index
                              ),
                            })
                          }
                        >
                          <Trash2 className="h-4 w-4" aria-hidden="true" />
                          Remove
                        </Button>
                      ) : null}
                    </div>
                  ))}
                  <InlineError>{errors[topic]}</InlineError>
                  {answers.expected_results.length < MAX_RESULTS ? (
                    <Button
                      type="button"
                      variant="outline"
                      className="gap-1.5"
                      onClick={() =>
                        setAnswers({
                          ...answers,
                          expected_results: [...answers.expected_results, EMPTY_RESULT],
                        })
                      }
                    >
                      <Plus className="h-4 w-4" aria-hidden="true" />
                      Add a result
                    </Button>
                  ) : null}
                </section>
              ) : (
                <div key={topic} className="space-y-2">
                  <Field label={label} htmlFor={topic} hint={question}>
                    <Textarea
                      id={topic}
                      rows={5}
                      maxLength={MAX_ANSWER}
                      value={answers[topic]}
                      aria-invalid={Boolean(errors[topic])}
                      onChange={(event) => change({ ...answers, [topic]: event.target.value })}
                    />
                  </Field>
                  <InlineError>{errors[topic]}</InlineError>
                </div>
              )
            )}
          </fieldset>

          <InlineError>{failure}</InlineError>
          {view.role_confirmed ? null : (
            <div className="flex flex-wrap items-center gap-4">
              <Button type="submit" disabled={sending} className="w-full sm:w-auto">
                {sending ? "Sending" : view.submitted_at ? "Send changed answers" : "Send answers"}
              </Button>
              <p role="status" className="text-sm">
                {saveState === "saving"
                  ? "Saving your draft"
                  : saveState === "saved"
                    ? "Draft saved"
                    : saveState === "failed"
                      ? "Your draft is not saved. Keep this page open; it saves again as you type."
                      : ""}
              </p>
            </div>
          )}
        </form>
      )}
    </main>
  );
}
