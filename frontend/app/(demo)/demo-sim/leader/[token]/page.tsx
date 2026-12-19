"use client";

// One invited leader's page. The link is the whole sign-in, so it shows that
// leader's own questions and answers and nothing about anybody else's. What is
// written is kept as a draft and reaches the company only on Send.
import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Check, Plus, Trash2 } from "lucide-react";

import { Logo } from "@/components/brand";
import { ErrorState, InlineError, LoadingRows, MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { day } from "@/lib/demo-sim/format";
import { leaderLink, openedByLeader, saveLeaderDraft, submitLeader, type LeaderLink } from "@/lib/demo-sim/hiring";
import { answerProblems, NO_ANSWERS, QUESTIONS, TOPIC_LABELS, TOPICS_FOR_TYPE, type Answers, type ExpectedResult, type Topic } from "@/lib/demo-sim/leader-brief";
import { act, update, useDemo, useLoaded } from "@/lib/demo-sim/store";

const AUTOSAVE_MS = 1200;
const MAX_RESULTS = 5;
const EMPTY_RESULT: ExpectedResult = { outcome: "", measure: "" };

export default function LeaderPage() {
  const { token } = useParams<{ token: string }>();
  const link = leaderLink(useDemo(), token);
  const loaded = useLoaded();
  return (
    <>
      <SkipToContent />
      <main id={MAIN_CONTENT_ID} tabIndex={-1} className="mx-auto w-full max-w-2xl px-5 py-8 outline-none sm:py-12">
        <div className="mb-8"><Logo height={32} href="/demo-sim" /></div>
        {!loaded ? (
          <LoadingRows rows={5} label="Loading your questions" />
        ) : "closed" in link ? (
          <>
            <h1 className="sr-only">Leader input</h1>
            <ErrorState title="This link cannot be used" description={link.closed} action={<Button asChild variant="outline"><Link href="/demo-sim/emails">See every email</Link></Button>} />
          </>
        ) : (
          <LeaderForm key={token} token={token} link={link} />
        )}
      </main>
    </>
  );
}

function LeaderForm({ token, link }: { token: string; link: Exclude<LeaderLink, { closed: string }> }) {
  const { invite, job, company, confirmed } = link;
  const topics = TOPICS_FOR_TYPE[invite.type];
  const [answers, setAnswers] = React.useState<Answers>(() => {
    const kept = invite.draft ?? invite.answers ?? NO_ANSWERS;
    return { ...kept, expected_results: kept.expected_results.length ? kept.expected_results : [EMPTY_RESULT] };
  });
  const [save, setSave] = React.useState<"idle" | "saving" | "saved">("idle");
  const [sending, setSending] = React.useState(false);
  const [sent, setSent] = React.useState(false);
  const [errors, setErrors] = React.useState<Partial<Record<Topic, string>>>({});
  const [failure, setFailure] = React.useState<string | null>(null);
  const pending = React.useRef<{ timer: number; answers: Answers } | null>(null);

  const keep = React.useCallback((draftAnswers: Answers) => {
    pending.current = null;
    try {
      update((draft) => saveLeaderDraft(draft, token, draftAnswers));
      setSave("saved");
    } catch (error) {
      setSave("idle");
      setFailure(error instanceof Error ? error.message : "Your draft is not saved. Keep this page open.");
    }
  }, [token]);

  React.useEffect(() => {
    update((draft) => openedByLeader(draft, token));
    // Leaving before the pause is over still keeps what was typed.
    return () => {
      if (!pending.current) return;
      window.clearTimeout(pending.current.timer);
      keep(pending.current.answers);
    };
  }, [token, keep]);

  const change = (next: Answers) => {
    setAnswers(next);
    setSent(false);
    setSave("saving");
    if (pending.current) window.clearTimeout(pending.current.timer);
    pending.current = { answers: next, timer: window.setTimeout(() => keep(next), AUTOSAVE_MS) };
  };
  const setRows = (rows: ExpectedResult[]) => change({ ...answers, expected_results: rows });
  const setRow = (index: number, part: Partial<ExpectedResult>) => setRows(answers.expected_results.map((row, i) => (i === index ? { ...row, ...part } : row)));

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = answerProblems(invite.type, answers);
    setErrors(found);
    const [first] = Object.keys(found);
    if (first) return document.getElementById(first)?.focus();
    if (pending.current) window.clearTimeout(pending.current.timer);
    pending.current = null;
    setSending(true);
    setFailure(null);
    try {
      await act((draft) => submitLeader(draft, token, answers));
      setSave("idle");
      setSent(true);
      document.getElementById(MAIN_CONTENT_ID)?.scrollIntoView?.();
    } catch (error) {
      setFailure(error instanceof Error ? error.message : "Please try again.");
    }
    setSending(false);
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-8">
      <header className="space-y-3">
        <h1 className="text-title-sm">{job.title} at {company.name}</h1>
        <p>
          Hello {invite.name}. {company.name} would like to know what this role is for before any candidate hears about it. Your
          answers go to the hiring team, and the assessment questions are written from what the company confirms.
        </p>
        {confirmed ? (
          <p role="status" className="font-medium">The role is confirmed, so answers are closed. Thank you for yours.</p>
        ) : sent ? (
          <p role="status" className="flex items-start gap-2 font-medium">
            <Check className="mt-1 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" /> Your answers are sent. You can change them here until the role is confirmed.
          </p>
        ) : invite.submittedAt ? (
          <p role="status">
            You sent your answers on {day(invite.submittedAt)}. You can change them and send them again until the role is confirmed.
            {invite.draft ? " You have changes you have not sent yet." : ""}
          </p>
        ) : (
          <p>Please answer by {day(invite.dueAt)}.</p>
        )}
      </header>

      <fieldset disabled={confirmed || sending} className="min-w-0 space-y-8">
        <legend className="sr-only">Your answers</legend>
        {topics.map((topic) =>
          topic === "expected_results" ? (
            <section key={topic} aria-labelledby="results-heading" className="space-y-3">
              <h2 id="results-heading" className="text-label font-medium">{TOPIC_LABELS[topic]}</h2>
              <p>{QUESTIONS[topic]}</p>
              {answers.expected_results.map((row, index) => (
                <div key={index} role="group" aria-label={`Result ${index + 1}`} className="space-y-3 rounded-xl border border-border p-4">
                  <FormField label="Result" htmlFor={index ? `result-${index}` : topic}>
                    <Input id={index ? `result-${index}` : topic} maxLength={200} value={row.outcome} onChange={(event) => setRow(index, { outcome: event.target.value })} />
                  </FormField>
                  <FormField label="How you will know" htmlFor={`measure-${index}`}>
                    <Input id={`measure-${index}`} maxLength={200} value={row.measure} onChange={(event) => setRow(index, { measure: event.target.value })} />
                  </FormField>
                  {answers.expected_results.length > 1 ? (
                    <Button type="button" size="sm" variant="outline" aria-label={`Remove result ${index + 1}`} onClick={() => setRows(answers.expected_results.filter((_, i) => i !== index))}>
                      <Trash2 aria-hidden="true" /> Remove
                    </Button>
                  ) : null}
                </div>
              ))}
              <InlineError>{errors[topic]}</InlineError>
              {answers.expected_results.length < MAX_RESULTS ? (
                <Button type="button" variant="outline" onClick={() => setRows([...answers.expected_results, EMPTY_RESULT])}><Plus aria-hidden="true" /> Add a result</Button>
              ) : null}
            </section>
          ) : (
            <FormField key={topic} label={TOPIC_LABELS[topic]} htmlFor={topic} hint={QUESTIONS[topic]} error={errors[topic]}>
              <Textarea id={topic} rows={5} maxLength={2000} value={answers[topic]} onChange={(event) => change({ ...answers, [topic]: event.target.value })} />
            </FormField>
          ),
        )}
      </fieldset>

      <InlineError>{failure}</InlineError>
      {confirmed ? null : (
        <div className="flex flex-wrap items-center gap-4">
          <Button type="submit" disabled={sending} className="w-full sm:w-auto">{sending ? "Sending" : invite.submittedAt ? "Send changed answers" : "Send answers"}</Button>
          <p role="status" className="text-sm">{save === "saving" ? "Saving your draft" : save === "saved" ? "Draft saved" : ""}</p>
        </div>
      )}
      <div className="rounded-lg border border-dashed border-input p-4 text-sm">
        <p className="mb-3 font-medium">Demo controls</p>
        <Button asChild size="sm" variant="outline">
          <Link
            href={`/demo-sim/company/jobs/${job.id}?tab=leaders`}
            onClick={() => update((draft) => { if (draft.personas.some((persona) => persona.id === invite.invitedBy)) draft.session.company = invite.invitedBy; })}
          >
            See what the hiring team sees
          </Link>
        </Button>
      </div>
    </form>
  );
}
