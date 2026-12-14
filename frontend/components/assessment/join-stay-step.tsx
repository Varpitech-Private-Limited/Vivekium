"use client";

// The optional Join and Stay questions (V-56), between consent and the
// proctoring shell: untimed, unproctored, one at a time, each skippable.
// The server never sends the employer's side, so nothing here can show it.

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { apiPost, apiPut } from "@/lib/api";

export interface JoinStayQuestion {
  key: string;
  section: string;
  text: string;
  kind: "notice" | "other_offers" | "text" | "choice" | "date" | "drivers" | "past_jobs";
  options?: string[];
}

export interface JoinStay {
  intro: string;
  questions: JoinStayQuestion[];
  answers: Record<string, unknown>;
  finished: boolean;
  due: boolean;
}

// The server takes driver keys; its question carries no option list.
const DRIVERS = [
  ["growth", "Growth"],
  ["scope", "Scope"],
  ["pay_path", "Pay path"],
  ["manager_style", "Manager style"],
  ["learning", "Learning"],
  ["location_flexibility", "Location or flexibility"],
] as const;

const ENDED_BY = ["My choice", "Layoff or closure", "Contract ended", "Career break"];
const EMPTY_JOB = { employer: "", from: "", to: "", reason: "", ended_by: "" };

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
              <p className="text-sm font-medium">{question.section}</p>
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

function Choices({
  legend,
  name,
  options,
  value,
  onChange,
}: {
  legend?: string;
  name: string;
  options: string[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <fieldset
      className="space-y-2"
      aria-labelledby={legend ? undefined : "join-stay-question"}
    >
      {legend ? <legend className="mb-2 text-sm font-medium">{legend}</legend> : null}
      {options.map((option) => (
        <label key={option} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
          <input
            type="radio"
            name={name}
            required
            className="h-4 w-4 shrink-0"
            checked={value === option}
            onChange={() => onChange(option)}
          />
          {option}
        </label>
      ))}
    </fieldset>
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
  const [days, setDays] = React.useState("");
  const [choice, setChoice] = React.useState("");
  const [date, setDate] = React.useState("");
  const [text, setText] = React.useState("");
  const [drivers, setDrivers] = React.useState<string[]>([]);
  const [jobs, setJobs] = React.useState([EMPTY_JOB]);

  function answer(): object {
    switch (question.kind) {
      case "notice":
        return { notice_days: Number(days), negotiable: choice };
      case "other_offers":
        return { status: choice, decision_date: choice === "None" ? null : date || null };
      case "choice":
        return { stance: choice };
      case "date":
        return { date };
      case "drivers":
        return { drivers };
      case "past_jobs":
        return { jobs };
      default:
        return { text };
    }
  }

  const setJob = (row: number, field: keyof typeof EMPTY_JOB, value: string) =>
    setJobs((current) =>
      current.map((job, i) => (i === row ? { ...job, [field]: value } : job))
    );

  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(answer());
      }}
    >
      {question.kind === "notice" ? (
        <>
          <label className="block space-y-1 text-sm font-medium">
            Notice period in days
            <Input
              type="number"
              min={0}
              max={365}
              step={1}
              required
              value={days}
              onChange={(event) => setDays(event.target.value)}
            />
          </label>
          <Choices
            legend="Can it be shortened or bought out?"
            name="negotiable"
            options={["Yes", "No"]}
            value={choice}
            onChange={setChoice}
          />
        </>
      ) : null}

      {question.kind === "other_offers" || question.kind === "choice" ? (
        <Choices
          name={question.key}
          options={
            question.options ??
            (question.kind === "choice" ? [] : ["None", "In progress", "Holding"])
          }
          value={choice}
          onChange={setChoice}
        />
      ) : null}
      {question.kind === "other_offers" && choice && choice !== "None" ? (
        <label className="block space-y-1 text-sm font-medium">
          When will you decide? (optional)
          <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        </label>
      ) : null}

      {question.kind === "date" ? (
        <Input
          type="date"
          required
          aria-labelledby="join-stay-question"
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
      ) : null}

      {question.kind === "text" ? (
        <>
          <Textarea
            required
            rows={5}
            aria-labelledby="join-stay-question"
            aria-describedby="join-stay-limit"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <p id="join-stay-limit" className="text-sm">
            Up to 120 words.
          </p>
        </>
      ) : null}

      {question.kind === "drivers" ? (
        <fieldset className="space-y-2" aria-labelledby="join-stay-question">
          <p className="text-sm">Pick up to three.</p>
          {DRIVERS.map(([key, label]) => (
            <label key={key} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
              <input
                type="checkbox"
                className="h-4 w-4 shrink-0"
                checked={drivers.includes(key)}
                disabled={!drivers.includes(key) && drivers.length >= 3}
                onChange={(event) =>
                  setDrivers((current) =>
                    event.target.checked
                      ? [...current, key]
                      : current.filter((item) => item !== key)
                  )
                }
              />
              {label}
            </label>
          ))}
        </fieldset>
      ) : null}

      {question.kind === "past_jobs" ? (
        <>
          {jobs.map((job, row) => (
            // Rows are only ever removed from the end, so the index is a stable key.
            <fieldset key={row} className="space-y-3 rounded-md border border-border p-4">
              <legend className="px-1 text-sm font-medium">Job {row + 1}</legend>
              <label className="block space-y-1 text-sm">
                Employer
                <Input
                  required
                  value={job.employer}
                  onChange={(event) => setJob(row, "employer", event.target.value)}
                />
              </label>
              <div className="grid gap-3 sm:grid-cols-2">
                {(["from", "to"] as const).map((field) => (
                  <label key={field} className="block space-y-1 text-sm">
                    {field === "from" ? "From (month)" : "To (month)"}
                    {/* Browsers without a month picker show a text box. */}
                    <Input
                      type="month"
                      required
                      placeholder="YYYY-MM"
                      pattern="\d{4}-(0[1-9]|1[0-2])"
                      value={job[field]}
                      onChange={(event) => setJob(row, field, event.target.value)}
                    />
                  </label>
                ))}
              </div>
              <label className="block space-y-1 text-sm">
                Why did you leave? (up to 60 words)
                <Textarea
                  required
                  value={job.reason}
                  onChange={(event) => setJob(row, "reason", event.target.value)}
                />
              </label>
              <label className="block space-y-1 text-sm">
                How it ended
                <select
                  required
                  className="flex h-10 w-full rounded-lg border border-input bg-surface px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  value={job.ended_by}
                  onChange={(event) => setJob(row, "ended_by", event.target.value)}
                >
                  <option value="">Choose one</option>
                  {ENDED_BY.map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              </label>
            </fieldset>
          ))}
          <div className="flex flex-wrap gap-3">
            {jobs.length < 5 ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => setJobs((current) => [...current, EMPTY_JOB])}
              >
                Add another job
              </Button>
            ) : null}
            {jobs.length > 1 ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => setJobs((current) => current.slice(0, -1))}
              >
                Remove the last job
              </Button>
            ) : null}
          </div>
        </>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <Button
          type="submit"
          size="lg"
          disabled={busy || (question.kind === "drivers" && drivers.length === 0)}
        >
          Save and continue
        </Button>
        <Button
          type="button"
          size="lg"
          variant="outline"
          disabled={busy}
          onClick={() => onSave(null)}
        >
          Skip this question
        </Button>
      </div>
    </form>
  );
}
