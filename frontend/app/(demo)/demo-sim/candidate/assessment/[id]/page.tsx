"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { CheckCircle2, ClipboardCheck } from "lucide-react";

import { EmptyState, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { agreeToAssessment, findCompany, findJob, finishAssessment } from "@/lib/demo-sim/actions";
import { MAX_ANSWERS, MIN_ANSWERS, nextTurn } from "@/lib/demo-sim/assessment";
import { act } from "@/lib/demo-sim/store";
import type { Application, Assessment, DemoState, Job } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";
import { DemoPage } from "../../../_components/demo-shell";
import { useCandidate } from "../../../_components/use-candidate";

// The product's own consent wording (backend/app/services/consent_catalog.py).
const CONSENTS = [
  "The assessment report for this job is tied to this job only. When the employer closes the position it is automatically and permanently removed.",
  "My assessment recordings will be stored and may be accessed by this employer for its hiring decision.",
  "All information I have provided is accurate and complete.",
];
const sentence = (refused: unknown) => (refused instanceof Error ? refused.message : "That did not work. Please try again.");
const JOIN_STAY = ["How soon could you join?", "What would make you stay in a role for several years?", "Is there anything that could stop you from joining?"];

const edit = (id: string, change: (assessment: Assessment) => void) => (draft: DemoState) => {
  const row = draft.applications.find((item) => item.id === id);
  if (row) change(row.assessment);
};

export default function AssessmentPage() {
  const { id } = useParams<{ id: string }>();
  const { candidate, state } = useCandidate();
  const application = state.applications.find((a) => a.id === id && a.candidateId === candidate.id);
  const job = application && findJob(state, application.jobId);
  const company = findCompany(state, job?.companyId);

  if (!application || !job || !company) {
    return (
      <DemoPage title="Assessment">
        <EmptyState icon={ClipboardCheck} title="This assessment is not available" description="The demo data may have been reset since the link was made." action={<Back />} />
      </DemoPage>
    );
  }
  const { assessment, stage } = application;
  return (
    <DemoPage title={`Assessment for ${job.title}`} description={`For ${company.name}. A conversation about your own work.`}>
      <div className="mx-auto max-w-3xl">
        {assessment.status === "complete" ? (
          <EmptyState icon={CheckCircle2} title="Your assessment is complete" description={`Thank you. ${company.name} has your analysis, and a person there will make the decision.`} action={<Back />} />
        ) : stage !== "Action needed" ? (
          <EmptyState icon={ClipboardCheck} title="There is no assessment to take" description="The company invites each candidate itself. You will be told here and by email." action={<Back />} />
        ) : !assessment.consentedAt ? (
          <ConsentStep application={application} company={company.name} />
        ) : assessment.joinStay === null ? (
          <JoinStayStep application={application} />
        ) : (
          <Conversation application={application} job={job} />
        )}
      </div>
    </DemoPage>
  );
}

const Back = () => (
  <Button asChild>
    <Link href="/demo-sim/candidate/applications">Back to Applied Jobs</Link>
  </Button>
);

function ConsentStep({ application, company }: { application: Application; company: string }) {
  const [ticked, setTicked] = React.useState<string[]>([]);
  const [copy, setCopy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const begin = async () => {
    setBusy(true);
    try {
      await act((draft) => agreeToAssessment(draft, application.id, CONSENTS, copy));
    } catch (refused) {
      setError(sentence(refused));
      setBusy(false);
    }
  };

  return (
    <Section title="Before your assessment">
      <div className="space-y-5 text-sm leading-6">
        <p>
          You will have a written conversation about your experience. Your answers are used to prepare a V-HINT Analysis
          for {company}, graded in words. AI helps to ask and to summarise. A person makes the hiring decision.
        </p>
        <p>
          Your personal data is used for this purpose only, under India&apos;s Digital Personal Data Protection Act, 2023.
          You may withdraw this consent later from Privacy and consent.
        </p>
        <p className="font-medium">
          In the product the camera and microphone are on during the assessment. This demo does not use either.
        </p>
        <fieldset className="space-y-3 rounded-md border border-border bg-muted/40 p-4">
          <legend className="px-1 font-medium">Please agree to each of these</legend>
          {CONSENTS.map((text) => (
            <label key={text} className="flex cursor-pointer gap-3">
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 shrink-0"
                checked={ticked.includes(text)}
                onChange={(event) => setTicked(event.target.checked ? [...ticked, text] : ticked.filter((item) => item !== text))}
              />
              <span>{text}</span>
            </label>
          ))}
        </fieldset>
        <label className="flex cursor-pointer gap-3 rounded-md border border-border p-4">
          <input type="checkbox" className="mt-1 h-4 w-4 shrink-0" checked={copy} onChange={(event) => setCopy(event.target.checked)} />
          <span>I would like a copy of my analysis once the decision is made. This is optional.</span>
        </label>
        {error ? <p role="alert" className="font-medium text-destructive">{error}</p> : null}
        <div className="flex flex-wrap gap-3">
          <Button size="lg" disabled={busy || ticked.length < CONSENTS.length} onClick={() => void begin()}>
            {busy ? "Recording" : "I agree to each of these"}
          </Button>
          <Button asChild size="lg" variant="outline">
            <Link href="/demo-sim/candidate/applications">Not now</Link>
          </Button>
        </div>
      </div>
    </Section>
  );
}

function JoinStayStep({ application }: { application: Application }) {
  const [answers, setAnswers] = React.useState<Record<string, string>>({});
  const [busy, setBusy] = React.useState(false);
  const save = async (joinStay: Record<string, string>) => {
    setBusy(true);
    await act(edit(application.id, (assessment) => void (assessment.joinStay = joinStay)));
  };
  return (
    <Section title="Joining and staying" description="Three optional questions. They are not graded.">
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          void save(answers);
        }}
      >
        {JOIN_STAY.map((question, index) => (
          <FormField key={question} label={question} htmlFor={`join-${index}`}>
            <Input id={`join-${index}`} maxLength={300} value={answers[question] ?? ""} onChange={(event) => setAnswers({ ...answers, [question]: event.target.value })} />
          </FormField>
        ))}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={busy}>Continue</Button>
          <Button type="button" variant="outline" disabled={busy} onClick={() => void save({})}>Skip these</Button>
        </div>
      </form>
    </Section>
  );
}

function Conversation({ application, job }: { application: Application; job: Job }) {
  const { turns } = application.assessment;
  const [answer, setAnswer] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const box = React.useRef<HTMLTextAreaElement>(null);
  const current = nextTurn(job, turns);
  const answered = turns.filter((turn) => turn.answer !== null);

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy || !current) return;
    const text = answer.trim();
    if (!text) {
      setError("Write an answer first. A few sentences is plenty.");
      return;
    }
    setBusy(true);
    try {
      await act((draft) => {
        edit(application.id, (assessment) => {
          assessment.status = "in progress";
          assessment.turns.push({ ...current, answer: text });
        })(draft);
        const row = draft.applications.find((item) => item.id === application.id);
        if (row && nextTurn(job, row.assessment.turns) === null) finishAssessment(draft, application.id);
      });
      setAnswer("");
    } catch (refused) {
      setError(sentence(refused));
    } finally {
      setBusy(false);
    }
    box.current?.focus();
  };

  if (!current) return null;
  return (
    <section className="rounded-xl border border-border bg-surface" aria-label="Assessment conversation">
      <ol className="space-y-5 p-5 sm:p-7" aria-live="polite">
        {[...answered, current].map((turn, index) => (
          <React.Fragment key={index}>
            <Bubble from="Interviewer">{turn.question}</Bubble>
            {turn.answer === null ? null : <Bubble from="You">{turn.answer}</Bubble>}
          </React.Fragment>
        ))}
      </ol>
      <form onSubmit={send} noValidate className="space-y-3 border-t border-border p-5 sm:p-7">
        <Label htmlFor="assessment-answer">Your answer</Label>
        <Textarea
          ref={box}
          id="assessment-answer"
          rows={5}
          maxLength={4000}
          value={answer}
          aria-invalid={error ? true : undefined}
          aria-describedby="assessment-help"
          onChange={(event) => {
            setAnswer(event.target.value);
            setError(null);
          }}
        />
        <p id="assessment-help" className="text-sm">
          The next question depends on what you write. Expect {MIN_ANSWERS} to {MAX_ANSWERS} questions. This sample
          interviewer follows a script and looks only at detail, so its grades mean nothing about you.
        </p>
        {error ? <p role="alert" className="text-sm font-medium text-destructive">{error}</p> : null}
        <Button type="submit" disabled={busy}>{busy ? "Sending" : "Send answer"}</Button>
      </form>
    </section>
  );
}

function Bubble({ from, children }: { from: "Interviewer" | "You"; children: React.ReactNode }) {
  return (
    <li className={cn("max-w-[90%] rounded-xl px-4 py-3 text-sm leading-6", from === "You" ? "ml-auto bg-brand-600 text-white dark:text-black" : "bg-secondary")}>
      <p className="font-semibold">{from}</p>
      <p className="whitespace-pre-line">{children}</p>
    </li>
  );
}
