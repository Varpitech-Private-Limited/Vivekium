"use client";

// The V-HINT Analysis (4.0) on screen, in the owner's fixed order: header,
// candidate, job brief, Overall Analysis, the four parameters, Joining, Stay,
// Proctoring, Background Verification, transcript. Every word is the server's;
// this file adds headings and shapes. The PDF (backend services/vhint/pdf.py)
// has the same sections under the same headings.
import * as React from "react";
import { Check, CircleDashed, Minus, X } from "lucide-react";

import { LogoGlyph } from "@/components/brand/logo";
import { cn } from "@/lib/utils";
import {
  evidenceLead,
  correctLabel,
  isInterviewItem,
  optionsIn,
  paragraphs,
  type Code,
  type EmployerCheck,
  type Evidence,
  type Group,
  type InterviewItem,
  type Line,
  type Match,
  type Likely,
  type LikelyGrade,
  type ReportParameter,
  type Result,
  type TranscriptItem,
  type VHintReport,
} from "@/lib/vhint-report";
import { GradeBars, GradeChip, GradeMark, RadarChart } from "./grade";

const CARD = "rounded-2xl border border-border bg-surface p-4 sm:p-6";

function Prose({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cn("space-y-3 text-body", className)}>
      {paragraphs(text).map((part, index) => (
        <p key={index}>{part}</p>
      ))}
    </div>
  );
}

function Points({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="min-w-0">
      <h4 className="text-subheading">{title}</h4>
      <ul className="mt-2 list-disc space-y-1.5 pl-5 text-body marker:text-violet-600">
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function Probes({ about, items }: { about: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="rounded-lg bg-secondary p-4 sm:p-5">
      <h4 className="text-subheading">Recommended questions: {about}</h4>
      <ol className="mt-2 list-decimal space-y-2 pl-5 text-body">
        {items.map((item, index) => (
          <li key={index} className="pl-1">
            {item}
          </li>
        ))}
      </ol>
    </div>
  );
}

/** One section of the report: a heading the navigator points at, what it covers, and its grade. */
function Section({
  id,
  title,
  purpose,
  grade,
  children,
}: {
  id: string;
  title: string;
  purpose?: string;
  grade?: Match;
  children: React.ReactNode;
}) {
  return (
    <section id={id} tabIndex={-1} aria-labelledby={`${id}-title`} className="scroll-mt-36 space-y-4 outline-none lg:scroll-mt-20">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 border-b-2 border-ink pb-3">
        <div className="min-w-0">
          <h2 id={`${id}-title`} className="font-display text-title-sm">
            {title}
          </h2>
          {purpose ? <p className="mt-1 text-body">{purpose}</p> : null}
        </div>
        {grade ? <GradeChip grade={grade} className="px-3 py-1 text-body" /> : null}
      </div>
      {children}
    </section>
  );
}

/** Label and value pairs that wrap instead of clipping. */
function Facts({ rows, className }: { rows: [string, string | null][]; className?: string }) {
  return (
    <dl className={cn("grid gap-x-8 gap-y-4 roomy:grid-cols-2 broad:grid-cols-3", className)}>
      {rows.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-body-sm">{label}</dt>
          <dd className="break-words text-body font-semibold">{value || "Not provided"}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The brand violet band in light; a bordered card on the ink page in dark. */
function Header({ report }: { report: VHintReport }) {
  const { header, candidate, job } = report;
  const references: [string, string][] = [
    ["Report date", header.report_date],
    ["Candidate reference", header.candidate_reference],
    ["Job reference", header.job_reference],
  ];
  return (
    <div className="space-y-4">
      <header className="rounded-2xl bg-violet-600 p-5 text-white dark:border dark:border-border dark:bg-surface sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b border-white/25 pb-4">
          <p className="flex items-center gap-2.5 font-display text-heading">
            <LogoGlyph className="h-7 w-7 shrink-0" />
            {header.company}
          </p>
          <p className="text-body-sm">{header.legal_name}</p>
        </div>
        <h1 className="mt-5 font-display text-title-sm">{header.title}</h1>
        <p className="mt-1 max-w-3xl text-body">{header.subtitle}</p>
        <div className="mt-6 grid gap-6 roomy:grid-cols-[minmax(0,1fr)_auto]">
          <div className="min-w-0">
            <p className="break-words font-display text-title-sm">{candidate.name}</p>
            {candidate.headline ? <p className="text-body">{candidate.headline}</p> : null}
            <p className="mt-1 text-body">
              For {job.title}, {job.employer}
            </p>
          </div>
          <dl className="grid content-start gap-x-6 gap-y-1 text-body-sm roomy:grid-cols-[auto_auto]">
            {references.map(([label, value]) => (
              <React.Fragment key={label}>
                <dt>{label}</dt>
                <dd className="select-all break-words font-semibold">{value}</dd>
              </React.Fragment>
            ))}
          </dl>
        </div>
        <p className="mt-5 text-body-sm">{header.confidentiality}</p>
      </header>

      {report.from_earlier_assessment ? (
        <p role="note" className="rounded-lg border border-border bg-secondary p-4 text-body">
          This candidate took an earlier form of the assessment. The report shows the findings recorded at that time. Nothing
          was graded again, and anything that was never collected says Not assessed.
        </p>
      ) : null}

      <section id="vhint-candidate" tabIndex={-1} aria-labelledby="vhint-candidate-title" className={cn(CARD, "scroll-mt-36 outline-none lg:scroll-mt-20")}>
        <h2 id="vhint-candidate-title" className="mb-4 text-heading">
          About the candidate
        </h2>
        <Facts rows={candidate.facts.map((fact) => [fact.label, fact.value])} />
      </section>

      <section aria-labelledby="vhint-job-title" className={cn(CARD, "border-t-4 border-t-violet-600")}>
        <h2 id="vhint-job-title" className="mb-4 text-heading">
          The job
        </h2>
        <Facts
          rows={[
            ["Employer", job.employer],
            ["Position", job.title],
            ["Job level", job.grade_level],
            ["Location", job.location],
            ["Reporting to", job.reporting_line],
            ["Compensation", job.compensation],
            ["Joining requirement", job.joining_requirement],
          ]}
        />
      </section>

      <section aria-labelledby="vhint-scale-title" className={CARD}>
        <h2 id="vhint-scale-title" className="mb-3 text-heading">
          How to read the grades
        </h2>
        <dl className="grid gap-x-8 gap-y-3 broad:grid-cols-2">
          {report.scale.map((row) => (
            <div key={row.grade} className="grid gap-1.5 roomy:grid-cols-[10.5rem_minmax(0,1fr)] roomy:items-baseline">
              <dt>
                <GradeChip grade={row.grade} />
              </dt>
              <dd className="text-body-sm">{row.meaning}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}

function Overall({ report }: { report: VHintReport }) {
  const { overall } = report;
  return (
    <Section
      id="vhint-overall"
      title="Overall Analysis"
      purpose="What the four parameters say together. It is not a fifth parameter."
      grade={overall.grade}
    >
      <div className={CARD}>
        <div className="grid items-center gap-6 roomy:grid-cols-2">
          <RadarChart axes={overall.radar} name="Overall Analysis radar" />
          <GradeBars rows={overall.radar} label="Grade for each parameter" />
        </div>
        <div className="mt-6 grid gap-4 border-t border-border pt-5 roomy:grid-cols-2">
          <div>
            <p className="text-body-sm">Recommendation</p>
            <p className="text-heading">{overall.recommendation}</p>
          </div>
          <div>
            <p className="text-body-sm">How much evidence there is</p>
            <p className="text-heading">{overall.confidence}</p>
          </div>
        </div>
      </div>
      <Prose text={overall.narrative} className="border-l-4 border-violet-600 pl-4 sm:pl-6" />
      {overall.must_have_note ? (
        <p role="note" className="rounded-lg border border-border bg-secondary p-4 text-body font-medium">
          {overall.must_have_note}
        </p>
      ) : null}
      <div className={cn(CARD, "grid gap-6 broad:grid-cols-3")}>
        <Points title="Strengths" items={overall.strengths} />
        <Points title="Gaps" items={overall.gaps} />
        <Points title="What to focus on next" items={overall.focus} />
      </div>
    </Section>
  );
}

function EvidenceList({ items }: { items: Evidence[] }) {
  if (!items.length) return null;
  return (
    <ul aria-label="Evidence" className="mt-2 space-y-1.5 border-l-2 border-teal-600/50 pl-3 text-body-sm">
      {items.map((item, index) => (
        <li key={index}>
          <span className="font-semibold">{evidenceLead(item)}</span>
          {item.text}
        </li>
      ))}
    </ul>
  );
}

function LineRow({ line }: { line: Line }) {
  return (
    <li className="grid gap-x-6 gap-y-2 py-4 roomy:grid-cols-[13rem_minmax(0,1fr)]">
      <div className="min-w-0 space-y-1.5">
        <h5 className="break-words text-body font-semibold">{line.name}</h5>
        <GradeChip grade={line.grade} />
      </div>
      <div className="min-w-0">
        <p className="text-body">{line.finding}</p>
        <EvidenceList items={line.evidence} />
      </div>
    </li>
  );
}

function GroupBlock({ group }: { group: Group }) {
  return (
    <div className={CARD}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-heading">{group.label}</h3>
        <GradeChip grade={group.grade} />
      </div>
      {group.remarks ? <Prose text={group.remarks} className="mt-2" /> : null}
      {group.lines.length ? (
        <ul className="mt-3 divide-y divide-border border-t border-border">
          {group.lines.map((line) => (
            <LineRow key={line.name} line={line} />
          ))}
        </ul>
      ) : null}
    </div>
  );
}

const sectionId = (key: string) => `vhint-${key.replace(/_/g, "-")}`;

function Parameter({ parameter }: { parameter: ReportParameter }) {
  const { chart } = parameter;
  const radar = chart.length >= 3;
  const lists = [parameter.aligned, parameter.partial, parameter.gaps].filter((items) => items.length).length;
  return (
    <Section id={sectionId(parameter.key)} title={parameter.label} purpose={parameter.purpose} grade={parameter.grade}>
      <div className={CARD}>
        <div className={cn("grid items-center gap-6", radar && "roomy:grid-cols-2")}>
          <RadarChart axes={chart} name={`${parameter.label} radar`} />
          <GradeBars rows={chart} label={`${parameter.label}, part by part`} />
        </div>
        <dl className="mt-5 grid gap-4 border-t border-border pt-5 roomy:grid-cols-[minmax(0,1fr)_auto]">
          <div>
            <dt className="text-body-sm">What was covered</dt>
            <dd className="text-body">{parameter.coverage}</dd>
          </div>
          <div>
            <dt className="text-body-sm">How much evidence there is</dt>
            <dd className="text-body font-semibold">{parameter.confidence}</dd>
          </div>
        </dl>
      </div>
      {parameter.groups.map((group) => (
        <GroupBlock key={group.key} group={group} />
      ))}
      {lists ? (
        <div className={cn(CARD, "grid gap-6", lists === 3 && "broad:grid-cols-3", lists === 2 && "roomy:grid-cols-2")}>
          <Points title="Aligned" items={parameter.aligned} />
          <Points title="Partly aligned" items={parameter.partial} />
          <Points title="Gaps" items={parameter.gaps} />
        </div>
      ) : null}
      {parameter.contradictions.length || parameter.assumptions.length ? (
        <div className={cn(CARD, "grid gap-6 roomy:grid-cols-2")}>
          <Points title="Contradictions to clear up" items={parameter.contradictions} />
          <Points title="What this reading assumes" items={parameter.assumptions} />
        </div>
      ) : null}
      <div className="border-l-4 border-violet-600 pl-4 sm:pl-6">
        <h3 className="text-heading">Remarks</h3>
        <Prose text={parameter.remarks} className="mt-2" />
      </div>
      <Probes about={parameter.label} items={parameter.probes} />
    </Section>
  );
}

function LikelyGradeChip({ grade }: { grade: LikelyGrade }) {
  return (
    <span className="inline-flex whitespace-nowrap rounded-full border border-border px-2.5 py-0.5 text-body-sm font-semibold">
      {grade}
    </span>
  );
}

function LikelySection({ id, purpose, value }: { id: string; purpose: string; value: Likely }) {
  return (
    <Section id={id} title={value.title} purpose={purpose}>
      <div className={cn(CARD, "space-y-5")}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="font-display text-title-sm">{value.title}</p>
          <LikelyGradeChip grade={value.grade} />
        </div>
        <div>
          <h3 className="text-subheading">Remarks</h3>
          <Prose text={value.remark} className="mt-2" />
        </div>
        {value.checks.length ? (
          <dl className="divide-y divide-border border-y border-border">
            {value.checks.map((check) => (
              <div key={check.key} className="grid gap-x-6 gap-y-0.5 py-3 roomy:grid-cols-[13rem_8rem_minmax(0,1fr)]">
                <dt className="text-body font-semibold">{check.label}</dt>
                <dd className="text-body">{check.grade}</dd>
                <dd className="text-body">{check.reason}</dd>
              </div>
            ))}
          </dl>
        ) : null}
        <p className="text-body-sm">{value.survey}</p>
        <p className="text-body-sm">{value.limits}</p>
      </div>
      <Probes about={value.title} items={value.questions} />
    </Section>
  );
}

function Proctoring({ value }: { value: VHintReport["proctoring"] }) {
  const flagged = value.status === "Flagged for review";
  return (
    <Section id="vhint-proctoring" title="Proctoring and Session Integrity" purpose="What was observed during the assessment session. It never changes a grade.">
      <div className={cn(CARD, "space-y-5", flagged && "border-l-4 border-l-rating-4")}>
        <div>
          <p className="text-body-sm">Result</p>
          <p className="font-display text-title-sm">{value.status}</p>
          <Prose text={value.summary} className="mt-2" />
        </div>
        {value.checks.length ? (
          <dl className="grid gap-3 roomy:grid-cols-2 broad:grid-cols-3">
            {value.checks.map((check) => (
              <div key={check.label} className="rounded-lg border border-border p-3">
                <dt className="text-body-sm">{check.label}</dt>
                <dd className="text-body font-semibold">{check.status}</dd>
              </div>
            ))}
          </dl>
        ) : null}
        {value.events.length ? (
          <div>
            <h3 className="text-subheading">What was recorded</h3>
            <ul className="mt-2 divide-y divide-border border-y border-border">
              {value.events.map((event, index) => (
                <li key={index} className="grid gap-x-6 gap-y-0.5 py-3 roomy:grid-cols-[13rem_minmax(0,1fr)]">
                  <div className="text-body">
                    <p className="font-semibold">{event.label}</p>
                    <p className="text-body-sm tabular-nums">{event.at}</p>
                  </div>
                  <p className="text-body">{event.detail}</p>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        {value.review_note ? <p className="text-body font-medium">{value.review_note}</p> : null}
      </div>
    </Section>
  );
}

const CHECKS: [keyof EmployerCheck, string][] = [
  ["response", "Response"],
  ["period", "Employment period"],
  ["title", "Job title"],
  ["compensation", "Compensation"],
];
const THIRD_PARTY: [keyof EmployerCheck, string][] = [
  ["education", "Education"],
  ["address", "Address"],
  ["identity", "Identity proof"],
];
const THIRD_PARTY_TITLE = "Third-party checks by the previous employer";

function Background({ value }: { value: VHintReport["background"] }) {
  const cell = "border border-border px-3 py-2 align-top text-table";
  const head = "border border-white/25 bg-violet-600 px-3 py-2 text-left align-bottom text-body-sm font-semibold text-white dark:border-border dark:bg-secondary";
  return (
    <Section
      id="vhint-background"
      title="Background Verification"
      purpose="What previous employers have confirmed so far. It never changes a grade."
    >
      <p className="text-body">
        Status: <span className="font-semibold">{value.status}</span>
      </p>
      {value.employers.length ? (
        <>
          <div className="hidden broad:block">
            <table className="w-full border-collapse">
              <caption className="sr-only">Background verification, one row for each employer</caption>
              <thead>
                <tr>
                  <th scope="col" rowSpan={2} className={head}>
                    Previous employer
                  </th>
                  {CHECKS.map(([key, label]) => (
                    <th key={key} scope="col" rowSpan={2} className={head}>
                      {label}
                    </th>
                  ))}
                  <th scope="colgroup" colSpan={3} className={cn(head, "text-center")}>
                    {THIRD_PARTY_TITLE}
                  </th>
                </tr>
                <tr>
                  {THIRD_PARTY.map(([key, label]) => (
                    <th key={key} scope="col" className={head}>
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="bg-surface">
                {value.employers.map((row) => (
                  <tr key={row.employer}>
                    <th scope="row" className={cn(cell, "text-left font-semibold")}>
                      {row.employer}
                    </th>
                    {[...CHECKS, ...THIRD_PARTY].map(([key]) => (
                      <td key={key} className={cell}>
                        {row[key]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="space-y-4 broad:hidden">
            {value.employers.map((row) => (
              <li key={row.employer} className={CARD}>
                <h3 className="text-heading">{row.employer}</h3>
                <Facts className="mt-3" rows={CHECKS.map(([key, label]) => [label, row[key]])} />
                <h4 className="mt-4 border-t border-border pt-4 text-subheading">{THIRD_PARTY_TITLE}</h4>
                <Facts className="mt-3" rows={THIRD_PARTY.map(([key, label]) => [label, row[key]])} />
              </li>
            ))}
          </ul>
          <p className="text-body-sm">
            Each entry shows what the previous employer answered. Pending means no answer yet. Not reported means the
            employer did not say, and it is not a failed check.
          </p>
        </>
      ) : null}
    </Section>
  );
}

const RESULTS: Record<Result, { tone: string; icon: typeof Check }> = {
  Right: { tone: "border-rating-1/40 bg-rating-1-bg text-rating-1", icon: Check },
  "Strongest choice": { tone: "border-rating-1/40 bg-rating-1-bg text-rating-1", icon: Check },
  "Strong solution": { tone: "border-rating-1/40 bg-rating-1-bg text-rating-1", icon: Check },
  "Acceptable choice": { tone: "border-rating-2/40 bg-rating-2-bg text-rating-2", icon: Check },
  "Workable solution": { tone: "border-rating-2/40 bg-rating-2-bg text-rating-2", icon: Check },
  "Partly right": { tone: "border-rating-3/40 bg-rating-3-bg text-rating-3", icon: Minus },
  "Weak choice": { tone: "border-rating-4/40 bg-rating-4-bg text-rating-4", icon: Minus },
  "Weak solution": { tone: "border-rating-4/40 bg-rating-4-bg text-rating-4", icon: Minus },
  Wrong: { tone: "border-rating-5/40 bg-rating-5-bg text-rating-5", icon: X },
  "Harmful choice": { tone: "border-rating-5/40 bg-rating-5-bg text-rating-5", icon: X },
  "No response recorded": { tone: "border-dashed border-ink/50 text-ink", icon: CircleDashed },
};

function ResultChip({ result }: { result: Result }) {
  const { tone, icon: Icon } = RESULTS[result];
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded border px-2 py-0.5 text-body-sm font-semibold", tone)}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      {result}
    </span>
  );
}

function CodeBlock({ code, label }: { code: Code; label: string }) {
  return (
    <figure className="my-2">
      <figcaption className="text-body-sm">
        {label}, {code.language}
      </figcaption>
      <pre tabIndex={0} aria-label={`${label}, ${code.language}`} className="mt-1 overflow-x-auto rounded-lg border border-border bg-secondary p-3 font-mono text-body-sm">
        <code>{code.text}</code>
      </pre>
    </figure>
  );
}

/** The options chosen or correct, one to a line where there are several. */
function Said({ item, text }: { item: TranscriptItem; text: string }) {
  const options = optionsIn(item, text);
  return options ? (
    <ul className="list-disc space-y-1 pl-5">
      {options.map((option) => (
        <li key={option}>{option}</li>
      ))}
    </ul>
  ) : (
    text
  );
}

function Answer({ item }: { item: TranscriptItem }) {
  return (
    <li className="py-5">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <h4 className="min-w-0 flex-1 basis-64 text-body font-semibold">
          {item.reference ?? item.number}. {item.question}
        </h4>
        {item.result ? <ResultChip result={item.result} /> : null}
      </div>
      {item.code ? <CodeBlock code={item.code} label="Shown with the question" /> : null}
      <dl className="mt-3 space-y-3 text-body">
        <div className="border-l-4 border-violet-600 pl-4">
          <dt className="text-body-sm font-semibold">Candidate&apos;s answer</dt>
          <dd className="whitespace-pre-line break-words">
            <Said item={item} text={item.answer} />
            {item.answer_code ? <CodeBlock code={item.answer_code} label="Code written" /> : null}
          </dd>
        </div>
        {item.correct_answer ? (
          <div className="pl-5">
            <dt className="text-body-sm font-semibold">{correctLabel(item)}</dt>
            <dd className="whitespace-pre-line break-words">
              <Said item={item} text={item.correct_answer} />
            </dd>
          </div>
        ) : null}
        {item.explanation ? (
          <div className="pl-5">
            <dt className="text-body-sm font-semibold">Why</dt>
            <dd>{item.explanation}</dd>
          </div>
        ) : null}
      </dl>
    </li>
  );
}

/** One main question of an AI interview: its one extra turn when there was one, one grade word and a short reason. */
function InterviewAnswer({ item }: { item: InterviewItem }) {
  return (
    <li className="py-5">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <h4 className="min-w-0 flex-1 basis-64 text-body font-semibold">
          {item.position}. {item.question}
        </h4>
        <GradeChip grade={item.grade_word} />
      </div>
      <dl className="mt-3 space-y-3 text-body">
        <div className="border-l-4 border-violet-600 pl-4">
          <dt className="text-body-sm font-semibold">Candidate&apos;s answer</dt>
          <dd className="whitespace-pre-line break-words">{item.answer}</dd>
        </div>
        {item.extra_question ? (
          <>
            <div className="pl-5">
              <dt className="text-body-sm font-semibold">Further question</dt>
              <dd className="whitespace-pre-line break-words">{item.extra_question}</dd>
            </div>
            <div className="border-l-4 border-violet-600 pl-4">
              <dt className="text-body-sm font-semibold">Answer to the further question</dt>
              <dd className="whitespace-pre-line break-words">{item.extra_answer || "No response recorded"}</dd>
            </div>
          </>
        ) : null}
        <div className="pl-5">
          <dt className="text-body-sm font-semibold">Why</dt>
          <dd>{item.reason}</dd>
        </div>
      </dl>
    </li>
  );
}

/** Questions of one case sit under its situation, told once. */
function byCase(items: TranscriptItem[]): TranscriptItem[][] {
  const out: TranscriptItem[][] = [];
  for (const item of items) {
    const last = out.at(-1);
    if (item.case_title && last?.[0].case_title === item.case_title) last.push(item);
    else out.push([item]);
  }
  return out;
}

function Transcript({ value }: { value: VHintReport["transcript"] }) {
  return (
    <Section id="vhint-transcript" title="Questions and Answers" purpose={value.note}>
      {value.conduct_note ? (
        <p role="note" className="rounded-lg border border-border bg-secondary p-4 text-body">
          {value.conduct_note}
        </p>
      ) : null}
      {value.sections.map((section) => {
        const interview = section.items.filter(isInterviewItem);
        if (interview.length) {
          return (
            <div key={section.key} className={CARD}>
              <h3 className="text-heading">{section.label}</h3>
              <ul className="mt-3 divide-y divide-border border-t border-border">
                {interview.map((item) => (
                  <InterviewAnswer key={item.position} item={item} />
                ))}
              </ul>
            </div>
          );
        }
        const paper = section.items.filter((item): item is TranscriptItem => !isInterviewItem(item));
        return (
          <div key={section.key} className={CARD}>
            <h3 className="text-heading">{section.label}</h3>
            {byCase(paper).map((items) => {
              const [first] = items;
              return (
                <div key={first.number} className="border-t border-border first-of-type:mt-3">
                  {first.case_title ? (
                    <div className="mt-5 rounded-lg bg-secondary p-4">
                      <p className="text-subheading">{first.case_title}</p>
                      {first.situation ? <Prose text={first.situation} className="mt-1" /> : null}
                    </div>
                  ) : null}
                  <ul className="divide-y divide-border">
                    {items.map((item) => (
                      <Answer key={item.number} item={item} />
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        );
      })}
    </Section>
  );
}

type Stop = { id: string; label: string; grade?: Match };

const stops = (report: VHintReport): Stop[] => [
  { id: "vhint-candidate", label: "Candidate and job" },
  { id: "vhint-overall", label: "Overall Analysis", grade: report.overall.grade },
  ...report.parameters.map((parameter) => ({ id: sectionId(parameter.key), label: parameter.label, grade: parameter.grade })),
  { id: "vhint-joining", label: report.joining.title },
  { id: "vhint-stay", label: report.stay.title },
  { id: "vhint-proctoring", label: "Proctoring" },
  { id: "vhint-background", label: "Background Verification" },
  { id: "vhint-transcript", label: "Questions and Answers" },
];

function goTo(id: string) {
  const target = document.getElementById(id);
  if (!target) return;
  const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  target.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
  target.focus({ preventScroll: true });
}

/** The section being read: the last heading that passed the top of the view. */
function useCurrent(list: Stop[]): string {
  const [current, setCurrent] = React.useState(list[0].id);
  const ids = list.map((stop) => stop.id).join(" ");
  React.useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const seen = new Set<string>();
    const order = ids.split(" ");
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) seen.add(entry.target.id);
          else seen.delete(entry.target.id);
        }
        const first = order.find((id) => seen.has(id));
        if (first) setCurrent(first);
      },
      { rootMargin: "-20% 0px -65% 0px" }
    );
    for (const id of order) {
      const node = document.getElementById(id);
      if (node) observer.observe(node);
    }
    return () => observer.disconnect();
  }, [ids]);
  return current;
}

function Navigator({ report, inDialog }: { report: VHintReport; inDialog: boolean }) {
  const list = stops(report);
  const current = useCurrent(list);
  return (
    <>
      <div
        className={cn(
          "sticky z-20 -mx-1 border-b border-border bg-background px-1 py-2 lg:hidden",
          inDialog ? "-top-6" : "top-[7.5rem] md:top-14"
        )}
      >
        <label className="flex items-center gap-3 text-body-sm font-medium">
          <span className="shrink-0">Go to</span>
          <select
            value={current}
            onChange={(event) => goTo(event.target.value)}
            className="h-11 w-full min-w-0 rounded-md border border-input bg-background px-3 text-body"
          >
            {list.map((stop) => (
              <option key={stop.id} value={stop.id}>
                {stop.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <nav
        aria-label="Report sections"
        className={cn("sticky hidden self-start overflow-y-auto lg:block", inDialog ? "top-0 max-h-[80vh]" : "top-20 max-h-[calc(100vh-6rem)]")}
      >
        <ul className="border-l border-border">
          {list.map((stop) => (
            <li key={stop.id}>
              <a
                href={`#${stop.id}`}
                aria-current={current === stop.id ? "true" : undefined}
                onClick={(event) => {
                  event.preventDefault();
                  goTo(stop.id);
                }}
                className={cn(
                  "-ml-px flex items-center justify-between gap-2 border-l-2 border-transparent py-2 pl-3 pr-2 text-body-sm hover:border-ink",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
                  current === stop.id && "border-violet-600 font-semibold"
                )}
              >
                {stop.label}
                {stop.grade ? (
                  <span title={stop.grade}>
                    <GradeMark grade={stop.grade} />
                    <span className="sr-only">{stop.grade}</span>
                  </span>
                ) : null}
              </a>
            </li>
          ))}
        </ul>
      </nav>
    </>
  );
}

export function VHintReportView({ report, inDialog = false }: { report: VHintReport; inDialog?: boolean }) {
  return (
    <div className="gap-8 lg:grid lg:grid-cols-[12.5rem_minmax(0,1fr)]">
      <Navigator report={report} inDialog={inDialog} />
      <article aria-label={`${report.header.title}, ${report.candidate.name}`} className="mt-4 min-w-0 [container-type:inline-size] space-y-10 lg:mt-0">
        <Header report={report} />
        <Overall report={report} />
        {report.parameters.map((parameter) => (
          <Parameter key={parameter.key} parameter={parameter} />
        ))}
        <LikelySection
          id="vhint-joining"
          purpose="Join and Stay. Based on what the candidate told us. It is separate from the four parameters."
          value={report.joining}
        />
        <LikelySection
          id="vhint-stay"
          purpose="Join and Stay. Based on what the candidate told us, for the years the employer chose."
          value={report.stay}
        />
        <Proctoring value={report.proctoring} />
        <Background value={report.background} />
        <Transcript value={report.transcript} />
      </article>
    </div>
  );
}
