"use client";

// The V-HINT Analysis (5.0) on screen, laid out as the owner's Version 14
// sample report (build document 2026-12-27, section 8): one summary page, the
// four parts, Join and Stay, what the person expects, the first 90 days,
// background verification, conversation notes, and the full conversation last.
// Every sentence is the server's; this file adds headings and shapes. Violet is
// the accent only (grade chips, bars, charts, small labels); fills are ink and
// grey (W-105). The PDF (backend services/vhint/pdf.py) has the same sections
// in the same order under the same headings.
import * as React from "react";

import { cn } from "@/lib/utils";
import { paragraphs } from "@/lib/vhint-report";
import type { Grade, Item, Likely, Part, Proof, VHintReport } from "@/lib/vhint-report-v14";
import { GradeScale, GradeWord, ProofTag, RadarChart } from "./grade";

const CARD = "rounded-[20px] border border-border bg-surface p-4 roomy:p-5";
const PALE = "rounded-xl bg-secondary";

/** In place of a table the report holds no rows for; the PDF prints the same. */
export const NOT_RECORDED = "Not recorded in this report.";

/** Headings the 5.0 payload leaves to the page, in the sample's words. */
export const ITEMS_TITLE: Record<Part["key"], string> = {
  job_requirements: "Each requirement",
  functional_alignment: "Each area",
  business_match: "Each area",
  performance_outcomes: "Each agreed result",
};

/** A grade, and the proof level beside it when there is one. */
function Graded({ grade, proof }: { grade: Grade; proof?: Proof | null }) {
  return (
    <span className="inline-flex flex-wrap items-center justify-end gap-2">
      {proof ? <ProofTag proof={proof} /> : null}
      <GradeWord grade={grade} />
    </span>
  );
}

/** "Remarks." and the server's remark, one paragraph per block of text. */
function Remark({ text, className }: { text: string; className?: string }) {
  const [first, ...rest] = paragraphs(text);
  if (!first) return null;
  return (
    <div className={cn("mt-3 space-y-3 text-body leading-relaxed", className)}>
      <p>
        <b className="text-ink">Remarks.</b> {first}
      </p>
      {rest.map((part, index) => (
        <p key={index}>{part}</p>
      ))}
    </div>
  );
}

function Quote({ text }: { text: string | null }) {
  if (!text) return null;
  return (
    <p className={cn(PALE, "mt-3 px-4 py-2.5 text-body text-ink")}>
      <b>Their words:</b> “{text.replace(/^[“"]|[”"]$/g, "")}”
    </p>
  );
}

function Questions({ items }: { items: string[] }) {
  if (!items.length) return null;
  return (
    <div className={cn(PALE, "mt-4 break-inside-avoid p-4")}>
      <h4 className="text-subheading">Recommended questions for the interview team</h4>
      <ol className="mt-1.5 list-decimal space-y-1 pl-5 text-body">
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ol>
    </div>
  );
}

type Line = { label: string; grade: Grade };

/** One row of grades: the name, four blocks and the word. */
function GradeRow({ line }: { line: Line }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 py-2">
      <span className="min-w-0 flex-1 basis-40 text-body font-semibold text-ink">{line.label}</span>
      <span className="flex items-center gap-3">
        <GradeScale grade={line.grade} />
        {/* A fixed column, so the bars of every row line up. */}
        <span className="flex min-w-[6.5rem] justify-end">
          <GradeWord grade={line.grade} />
        </span>
      </span>
    </li>
  );
}

function GradeRows({ lines, label }: { lines: Line[]; label: string }) {
  return (
    <ul aria-label={label} className="min-w-0">
      {lines.map((line) => (
        <GradeRow key={line.label} line={line} />
      ))}
    </ul>
  );
}

function Radar({ lines, name }: { lines: Line[]; name: string }) {
  return <RadarChart axes={lines} name={name} className="max-w-[20rem]" />;
}

/** What sits beside an item's title: its kind, or for an agreed result whether it was reached. */
const tagOf = (item: Item): string | null =>
  item.kind === "Agreed result" ? (item.reached ?? null) : item.kind === "Area" ? null : item.kind;

/** One sub-parameter or result: its title, tag, proof and grade, then the remark and where it was read. */
function ItemBlock({ title, tag, grade, proof, remark, source }: { title: string; tag?: string | null; grade: Grade; proof: Proof | null; remark: string; source: string }) {
  return (
    <li className="break-inside-avoid border-t border-border py-3 first:border-t-0">
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
        <h4 className="text-subheading">{title}</h4>
        {tag ? <span className="text-body-sm font-semibold text-muted-foreground">{tag}</span> : null}
        <span className="flex-1" />
        <Graded grade={grade} proof={proof} />
      </div>
      <p className="mt-1.5 text-body leading-relaxed">
        {remark}
        {source ? (
          <>
            {" "}
            <span className="whitespace-nowrap font-semibold text-violet-700">{source}</span>
          </>
        ) : null}
      </p>
    </li>
  );
}

function Section({
  id,
  eyebrow,
  title,
  purpose,
  aside,
  children,
}: {
  id: string;
  eyebrow: string;
  title: string;
  purpose?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-20">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <p className="text-body-sm font-semibold text-violet-700">{eyebrow}</p>
          <h2 id={`${id}-title`} className="font-display text-title-sm">
            {title}
          </h2>
          {purpose ? <p className="text-body">{purpose}</p> : null}
        </div>
        {aside}
      </div>
      {children}
    </section>
  );
}

/** A table on a wide screen; on a phone, one card per row with each value under its column name. */
function Rows({ caption, head, rows }: { caption: string; head: string[]; rows: React.ReactNode[][] }) {
  if (!rows.length) return <p className="text-body">{NOT_RECORDED}</p>;
  return (
    <>
      <div className="hidden broad:block">
        <table className="w-full border-collapse text-table">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              {head.map((label) => (
                <th key={label} scope="col" className="bg-ink px-3 py-2 text-left font-semibold text-white first:rounded-tl-lg last:rounded-tr-lg">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((cells, row) => (
              <tr key={row} className="break-inside-avoid">
                {cells.map((cell, index) =>
                  index === 0 ? (
                    <th key={index} scope="row" className="border-b border-border px-3 py-2 text-left align-top font-semibold text-ink">
                      {cell}
                    </th>
                  ) : (
                    <td key={index} className="border-b border-border px-3 py-2 align-top">
                      {cell}
                    </td>
                  )
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul aria-label={caption} className="space-y-3 broad:hidden">
        {rows.map((cells, row) => (
          <li key={row} className="rounded-xl border border-border p-3">
            <div className="text-subheading">{cells[0]}</div>
            <dl className="mt-2 grid gap-2">
              {cells.slice(1).map((cell, index) => (
                <div key={index} className="min-w-0">
                  <dt className="text-body-sm">{head[index + 1]}</dt>
                  <dd className="break-words text-body">{cell}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
    </>
  );
}

/** A value with what the employer's reply said of it beneath ("Confirmed"). */
function Noted({ main, note }: { main: string; note?: string | null }) {
  return (
    <>
      {main}
      {note ? <small className="block text-body-sm text-muted-foreground">{note}</small> : null}
    </>
  );
}

/** Teal only for what a previous employer confirmed (W-105). */
const CONFIRMED = new Set(["Replied", "Confirmed", "Checked"]);
const SETTLED = new Set(["Supported", "Meets the need", "Reached"]);

/** A word that answers a row: settled, confirmed by an employer, or still open. */
function Status({ word }: { word: string }) {
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap rounded-full border px-2.5 py-0.5 text-body-sm font-semibold",
        CONFIRMED.has(word)
          ? "border-teal-50 bg-teal-50 text-teal-700"
          : SETTLED.has(word)
            ? "border-ink text-ink"
            : "border-border bg-secondary text-ink"
      )}
    >
      {word}
    </span>
  );
}

function SummaryPage({ report }: { report: VHintReport }) {
  const { header, candidate, job, summary, scale } = report;
  const brief: [string, string | null][] = [
    ["Employer", job.employer],
    ["Position", job.title],
    ["Location", job.location],
    ["Reporting to", job.reporting_to],
    ["Pay for the role", job.pay],
    ["Joining", job.joining],
  ];
  return (
    <section id="vhint-summary" aria-labelledby="vhint-summary-title" className="grid gap-3.5">
      <header className="flex flex-wrap items-center gap-5 rounded-[20px] bg-ink p-5 text-white roomy:px-6">
        <div className="min-w-0 flex-1 basis-60">
          <p className="text-body-sm font-semibold text-white/80">{header.title}</p>
          <h1 id="vhint-summary-title" className="break-words font-display text-title font-semibold leading-tight text-white">
            {candidate.name}
          </h1>
          <p className="mt-0.5 text-base">{candidate.headline}</p>
        </div>
        <p className="rounded-xl border border-white/40 px-3.5 py-2.5 text-body-sm leading-relaxed roomy:text-right">
          Employer view, confidential
          <br />
          <b className="select-all text-white">{header.candidate_reference}</b>
          <br />
          {header.report_date}
        </p>
      </header>

      {report.earlier_format ? (
        <p role="note" className={cn(PALE, "px-4 py-2.5 text-body text-ink")}>
          This report was written in an earlier format. It shows what was recorded then; anything that was not collected reads
          Not enough information.
        </p>
      ) : null}

      <dl className={cn(CARD, "grid gap-3.5 py-3 roomy:grid-cols-3 broad:grid-cols-6")}>
        {brief.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="text-body-sm">{label}</dt>
            <dd className="break-words text-body font-semibold leading-snug text-ink">{value || "Not stated"}</dd>
          </div>
        ))}
      </dl>

      {job.assessed_at || summary.coverage_note ? (
        <div role="note" className={cn(PALE, "space-y-1 px-4 py-2.5 text-body text-ink")}>
          {job.assessed_at ? <p>{job.assessed_at}</p> : null}
          {summary.coverage_note ? <p>{summary.coverage_note}</p> : null}
        </div>
      ) : null}

      <div className="grid gap-3.5 broad:grid-cols-[1fr_1.3fr]">
        <div className={cn(CARD, "px-2 py-2.5")}>
          <Radar lines={summary.parts} name="The four parts" />
        </div>
        <div className={cn(CARD, "grid content-center")}>
          <GradeRows lines={summary.parts} label="Grade for each part" />
        </div>
      </div>

      <div className={cn(CARD, "bg-secondary")}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-heading">Overall analysis</h2>
          <GradeWord grade={summary.overall} />
        </div>
        <Remark text={summary.remark} />
        {summary.missing_note ? <p className="mt-3 text-body font-semibold text-ink">{summary.missing_note}</p> : null}
      </div>

      <div className="grid gap-3.5 broad:grid-cols-2">
        <div className={CARD}>
          <h3 className="text-heading">Three strengths</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-body">
            {summary.strengths.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
        <div className={CARD}>
          <h3 className="text-heading">Confirm before you decide</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-body">
            {summary.confirm.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      </div>

      <div className={CARD}>
        <h3 className="text-heading">What each grade means for this job</h3>
        <p className="mt-1 text-body">{scale.note}</p>
        <dl className="mt-3 grid gap-3 roomy:grid-cols-2 broad:grid-cols-5">
          {scale.rows.map((row) => (
            <div key={row.grade}>
              <dt>
                <GradeWord grade={row.grade} />
              </dt>
              <dd className="mt-1.5 text-body-sm">{row.meaning}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

const sectionId = (key: string) => `vhint-${key.replace(/_/g, "-")}`;

function PartSection({ part, number }: { part: Part; number: number }) {
  return (
    <Section id={sectionId(part.key)} eyebrow={`Part ${number}`} title={part.label} purpose={part.purpose} aside={<Graded grade={part.grade} proof={part.proof} />}>
      <div className={CARD}>
        <div className="grid items-center gap-6 broad:grid-cols-[20rem_minmax(0,1fr)]">
          <Radar lines={part.groups} name={`${part.label}, area by area`} />
          <GradeRows lines={part.groups} label={`${part.label}, area by area`} />
        </div>
        <Remark text={part.remark} />
        <Quote text={part.quote} />

        {part.note ? <p className="mt-3 text-body">{part.note}</p> : null}
        <h3 className="mt-5 text-heading">{ITEMS_TITLE[part.key]}</h3>
        <ul>
          {part.items.map((item) => (
            <ItemBlock
              key={item.key}
              title={item.name}
              tag={tagOf(item)}
              grade={item.grade}
              proof={item.proof}
              remark={item.remark || item.reason || ""}
              source={item.source}
            />
          ))}
        </ul>

        {part.resume_claims.length ? (
          <>
            <h3 className="mb-3 mt-5 text-heading">Resume and answers</h3>
            <Rows
              caption="Resume claims and the answers given"
              head={["Resume claim", "Their answers", "Result"]}
              rows={part.resume_claims.map((row) => [row.claim, row.answers, <Status key="r" word={row.result} />])}
            />
          </>
        ) : null}

        {part.after_joining ? (
          <div className="break-inside-avoid">
            <h3 className="mt-5 text-heading">Performance after joining</h3>
            <p className="mt-1 text-body">How they are likely to perform in this job, by the measures your company uses for its own people.</p>
            <ul>
              <ItemBlock
                title="Against your own measures"
                grade={part.after_joining.grade}
                proof={part.after_joining.proof}
                remark={part.after_joining.remark || part.after_joining.reason || ""}
                source={part.after_joining.source}
              />
            </ul>
          </div>
        ) : null}

        <Questions items={part.questions} />
      </div>
    </Section>
  );
}

function LikelyCard({ value }: { value: Likely }) {
  return (
    <div className={CARD}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-heading">{value.label}</h3>
        <Graded grade={value.grade} proof={value.proof} />
      </div>
      <Remark text={value.remark} />
      <ul aria-label={`${value.label}, check by check`} className="mt-2">
        {value.checks.map((check) => (
          <li key={check.label} className="border-t border-border py-2 first:border-t-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <b className="text-body-sm text-ink">{check.label}</b>
              <GradeWord grade={check.grade} />
            </div>
            <p className="mt-0.5 text-body-sm">{check.reason}</p>
          </li>
        ))}
      </ul>
      {value.survey ? <p className="mt-3 text-body-sm">{value.survey}</p> : null}
    </div>
  );
}

function Background({ value }: { value: VHintReport["background"] }) {
  return (
    <Section
      id="vhint-background"
      eyebrow="Background verification"
      title="What past employers confirmed"
      purpose="With the candidate's consent, every previous employer is asked. The report shows who replied."
      aside={<Status word={value.status} />}
    >
      <div className={CARD}>
        {value.employers.length ? (
          <Rows
            caption="Background verification, one row for each previous employer"
            head={["Employer", "Reply", "Period", "Job title", "Pay", "Education", "Address", "Identity"]}
            rows={value.employers.map((row) => [
              <>
                {row.employer}
                {row.present ? <small className="block text-body-sm font-normal text-muted-foreground">Present employer</small> : null}
              </>,
              <Status key="reply" word={row.reply} />,
              <Noted key="period" main={row.period} note={row.period_note} />,
              <Noted key="title" main={row.title} note={row.title_note} />,
              <Status key="pay" word={row.pay} />,
              <Status key="education" word={row.education} />,
              <Status key="address" word={row.address} />,
              <Status key="identity" word={row.identity} />,
            ])}
          />
        ) : null}
        <Remark text={value.remark} />
        {value.note ? <p className="mt-3 text-body-sm">{value.note}</p> : null}
      </div>
    </Section>
  );
}

function ConversationNotes({ report }: { report: VHintReport }) {
  const { conversation_notes: notes, clarity } = report;
  return (
    <Section id="vhint-conversation-notes" eyebrow="Conversation notes" title="How the conversation took place" purpose={notes.note}>
      <dl className="grid gap-3 roomy:grid-cols-2 broad:grid-cols-4">
        {notes.facts.map((fact) => (
          <div key={fact.label} className="rounded-xl border border-border bg-surface px-4 py-3">
            <dt className="text-body-sm">{fact.label}</dt>
            <dd className="text-body font-semibold text-ink">{fact.value}</dd>
          </div>
        ))}
      </dl>
      <div className={cn(CARD, "mt-3.5")}>
        <Remark text={notes.remark} className="mt-0" />
        {notes.conduct ? <p className="mt-3 text-body text-ink">{notes.conduct}</p> : null}
        <p className="mt-3 text-body font-semibold text-ink">{notes.identity}</p>
      </div>
      {clarity ? (
        <div className={cn(CARD, "mt-3.5")}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-heading">Clarity of answers</h3>
            <Graded grade={clarity.grade} proof={clarity.proof} />
          </div>
          <Remark text={clarity.remark} />
        </div>
      ) : null}
    </Section>
  );
}

function Conversation({ value }: { value: VHintReport["questions_answers"] }) {
  return (
    <Section id="vhint-conversation" eyebrow="Questions and answers" title="The full conversation" purpose={value.note}>
      <ol className={CARD}>
        {value.items.map((item) => (
          <li key={item.ref} className="break-inside-avoid border-t border-border py-3.5 first:border-t-0 first:pt-0">
            <p className="text-body-sm font-semibold text-muted-foreground">
              {item.ref}. {[item.kind, item.mode].filter(Boolean).join(" · ")}
            </p>
            <p className="mt-0.5 text-body font-semibold text-ink">{item.question}</p>
            <p className={cn(PALE, "mt-1.5 whitespace-pre-line break-words px-3.5 py-2.5 text-body")}>
              {item.answer ?? <i>Private answer. Topic for discussion: {item.private_topic}.</i>}
            </p>
          </li>
        ))}
      </ol>
    </Section>
  );
}

export function VHintReportView({ report }: { report: VHintReport }) {
  return (
    <article aria-label={`${report.header.title}, ${report.candidate.name}`} className="min-w-0 space-y-8 text-muted-foreground [container-type:inline-size]">
      <SummaryPage report={report} />
      {report.parts.map((part, index) => (
        <PartSection key={part.key} part={part} number={index + 1} />
      ))}
      <Section id="vhint-join-stay" eyebrow="Part 5" title="Join and Stay" purpose={report.join_stay.note}>
        <div className="grid gap-3.5 broad:grid-cols-2">
          <LikelyCard value={report.join_stay.join} />
          <LikelyCard value={report.join_stay.stay} />
        </div>
        <Questions items={report.join_stay.questions} />
      </Section>
      <Section id="vhint-expects-offers" eyebrow="Expects and offers" title="What they expect and what the job offers" purpose="Settle the differences before the offer.">
        <div className={CARD}>
          <Rows
            caption="What the person expects and what the job offers"
            head={["Point", "They expect", "The job offers", "Result"]}
            rows={report.expects_offers.map((row) => [row.point, row.expects, row.offers, <Status key="r" word={row.result} />])}
          />
        </div>
      </Section>
      <Section id="vhint-first-90-days" eyebrow="First 90 days" title="If they join" purpose="Where they will need support, and what to agree early.">
        <div className={CARD}>
          <Rows
            caption="The first 90 days"
            head={["Time", "Support needed", "What the manager should agree"]}
            rows={report.first_90_days.map((row) => [row.period, row.support, row.agree])}
          />
        </div>
      </Section>
      <Background value={report.background} />
      <ConversationNotes report={report} />
      <Conversation value={report.questions_answers} />
      <footer className="border-t border-border pt-3.5 text-center text-body-sm">
        {report.header.company}, {report.header.legal_name}. {report.header.confidentiality}
      </footer>
    </article>
  );
}
