"use client";

// The V-HINT Analysis page in the spec's fixed order (section 3). Access and
// background verification are the page's ReportAccessPanel, below this view.
// Nothing here edits a grade or a question (V-07, V-08).
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { RatingLabel } from "@/components/rating-label";
import { EvidencePie, KiteChart, Meter, OutcomeTiles, ShortNote } from "./visuals";
import type { JoinStayLine, JoinStaySection, VHintReport } from "./types";

export const DECISIONS = [
  "Proceed to next round",
  "Hold",
  "Do not proceed",
  "Refer to the functional head",
];

const KEYS = ["A", "B", "C", "D"] as const;

function List({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm">
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  );
}

/** Long server text: one paragraph for each block separated by a blank line,
 * and the note under a text recorded as short. */
function Paragraphs({ text, short }: { text: string; short: boolean }) {
  return (
    <>
      {text
        .split(/\n\s*\n/)
        .filter((part) => part.trim())
        .map((part, index) => (
          <p key={index} className="text-sm">
            {part.trim()}
          </p>
        ))}
      {short ? <ShortNote /> : null}
    </>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <h2 className="text-lg font-bold">{title}</h2>
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  );
}

function DecisionPanel({
  report,
  onDecide,
}: {
  report: VHintReport;
  onDecide: (decision: string, reason: string) => Promise<void>;
}) {
  const [reason, setReason] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const decide = async (choice: string) => {
    setBusy(true);
    setError(null);
    try {
      await onDecide(choice, reason);
      setReason("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The decision was not saved.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section title="Hiring manager's decision">
      <p className="text-sm">
        {report.decision
          ? `Recorded: ${report.decision.choice}${
              report.decision.reason ? `. ${report.decision.reason}` : ""
            }`
          : "No decision recorded yet. Your decision is saved separately from the analysis."}
      </p>
      {report.can_decide ? (
        <>
          <label className="block text-sm font-medium">
            Reason (needed when you differ from the recommendation)
            <Textarea value={reason} onChange={(event) => setReason(event.target.value)} />
          </label>
          <div className="flex flex-wrap gap-2">
            {DECISIONS.map((choice) => (
              <Button key={choice} variant="outline" disabled={busy} onClick={() => decide(choice)}>
                {choice}
              </Button>
            ))}
          </div>
          {error ? (
            <p role="alert" className="text-sm font-medium text-destructive">
              {error}
            </p>
          ) : null}
        </>
      ) : null}
    </Section>
  );
}

function Line({
  line,
  footnote,
  short,
}: {
  line: JoinStayLine;
  footnote: string;
  short: boolean;
}) {
  return (
    <div className="space-y-2">
      <h3 className="text-sm font-semibold">{line.line}</h3>
      <Meter grade={line.grade} />
      <Paragraphs text={line.paragraph} short={short} />
      <p className="text-sm text-muted-foreground">{footnote}</p>
    </div>
  );
}

// Every word here is the server's (V-54), apart from the item headings.
function JoinStay({
  section,
  isShort,
}: {
  section: JoinStaySection;
  isShort: (location: string) => boolean;
}) {
  const { join, stay, footnote } = section;
  const reasons = stay.tenure.filter((job) => job.reason);
  return (
    <Section title={section.title}>
      <Line line={join} footnote={footnote} short={isShort("join_paragraph")} />
      <Line line={stay} footnote={footnote} short={isShort("stay_paragraph")} />
      {stay.drivers.length ? (
        <div>
          <h4 className="text-sm font-semibold">Top drivers</h4>
          <ul className="space-y-1 text-sm">
            {stay.drivers.map((driver) => (
              <li key={driver.key}>
                {driver.label}: <span className="font-semibold">{driver.fit}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {stay.own_words ? (
        <div>
          <h4 className="text-sm font-semibold">In the candidate&apos;s own words</h4>
          <p className="whitespace-pre-wrap text-sm">{stay.own_words}</p>
        </div>
      ) : null}
      {stay.tenure.length ? (
        <div>
          <h4 className="text-sm font-semibold">Tenure pattern</h4>
          <ul className="space-y-1 text-sm">
            {stay.tenure.map((job, index) => (
              <li key={index}>
                {job.employer}, {job.from} to {job.to}.{" "}
                <span className="text-muted-foreground">{job.source}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {reasons.length ? (
        <div>
          <h4 className="text-sm font-semibold">Reasons for leaving</h4>
          <p className="text-sm text-muted-foreground">
            As the candidate stated them. Not verified.
          </p>
          <ul className="space-y-1 text-sm">
            {reasons.map((job, index) => (
              <li key={index}>
                {job.employer}: {job.reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {stay.next_round_questions.length ? (
        <div>
          <h4 className="text-sm font-semibold">Questions for the next round</h4>
          <List items={stay.next_round_questions} />
        </div>
      ) : null}
    </Section>
  );
}

export function VHintReportView({
  report,
  onDecide,
}: {
  report: VHintReport;
  onDecide: (decision: string, reason: string) => Promise<void>;
}) {
  const { overall, parameters, facts } = report;
  const isShort = (location: string) => report.short_sections?.includes(location) ?? false;
  const compared = [
    ["Expected pay", facts.expected_pay, facts.requirements.pay_range],
    ["Notice period", facts.notice, facts.requirements.joining_window],
    ["Work mode and location", facts.work_mode_location, facts.requirements.work_mode_location],
  ] as const;
  const documents = [
    ["PAN", facts.documents.pan],
    ["Aadhaar", facts.documents.aadhaar],
    ["PF/UAN", facts.documents.pf_uan],
  ];

  return (
    <div className="space-y-6 break-words">
      <header className="text-sm">
        <h1 className="text-2xl font-bold">{report.candidate.name ?? "Candidate"}</h1>
        <p>
          {report.job.title}, {report.job.grade}
        </p>
        <p className="text-muted-foreground">
          V-HINT Analysis, Vivekium&apos;s Human Intelligence Analysis. {report.date}.{" "}
          {report.lock_status}.
        </p>
      </header>

      <Section title="Overall analysis">
        <KiteChart
          axes={KEYS.map((key) => ({ label: parameters[key].label, grade: parameters[key].grade }))}
        />
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <RatingLabel label={overall.phrase} />
          <span className="font-semibold">{overall.recommendation}</span>
        </p>
        <Paragraphs text={overall.summary} short={isShort("overall_summary")} />
        {overall.must_have_cap_applied ? (
          <p className="text-sm">A must-have skill was not shown, which limits the overall phrase.</p>
        ) : null}
        {overall.focus.length ? (
          <div>
            <h3 className="text-sm font-semibold">Where to focus</h3>
            <List items={overall.focus} />
          </div>
        ) : null}
        {overall.first_questions.length ? (
          <div>
            <h3 className="text-sm font-semibold">First questions</h3>
            <List items={overall.first_questions} />
          </div>
        ) : null}
      </Section>

      {KEYS.map((key) => {
        const parameter = parameters[key];
        const answers = report.qa[key] ?? [];
        return (
          <Section key={key} title={parameter.label}>
            <Meter grade={parameter.grade} />
            <Paragraphs text={parameter.summary} short={isShort(`parameters.${key}.summary`)} />
            {parameter.sub?.map((sub) => (
              <div key={sub.key} className="space-y-1 border-t border-border pt-3">
                <h3 className="text-sm font-semibold">{sub.label}</h3>
                <Meter grade={sub.grade} />
                <Paragraphs text={sub.text} short={isShort(`parameters.${key}.sub.${sub.key}`)} />
                {sub.key === "capabilities_at_grade" && parameter.expected_at_grade ? (
                  <p className="text-sm text-muted-foreground">
                    Expected at this grade: {parameter.expected_at_grade}
                  </p>
                ) : null}
                {sub.evidence ? <EvidencePie rows={sub.evidence} /> : null}
              </div>
            ))}
            {parameter.outcomes ? (
              <OutcomeTiles
                outcomes={parameter.outcomes}
                isShort={(id) => isShort(`parameters.${key}.outcomes.${id}`)}
              />
            ) : null}
            {parameter.probes.length ? (
              <div>
                <h3 className="text-sm font-semibold">Questions you may ask</h3>
                <List items={parameter.probes} />
              </div>
            ) : null}
            {answers.length ? (
              <details>
                <summary className="cursor-pointer text-sm font-semibold">Questions and answers</summary>
                <ul className="mt-2 space-y-3 text-sm">
                  {answers.map((row, index) => (
                    <li key={index}>
                      <p className="font-medium">{row.question}</p>
                      <p className="whitespace-pre-wrap">{row.answer}</p>
                      <p className="text-muted-foreground">V-HINT remark: {row.v_hint_remark}</p>
                    </li>
                  ))}
                </ul>
              </details>
            ) : null}
          </Section>
        );
      })}

      {report.proof.attached && report.proof.note ? (
        <p className="text-sm">Proof reviewed: {report.proof.note}</p>
      ) : null}

      <Section title="Facts for the decision">
        <p className="text-sm text-muted-foreground">Facts are not graded.</p>
        <dl className="space-y-2 text-sm">
          {compared.map(([label, fact, requirement]) => (
            <div key={label}>
              <dt className="font-semibold">{label}</dt>
              <dd>
                {fact.value}. {fact.vs_requirement}
                {fact.vs_requirement === requirement ? "" : `. Job: ${requirement}`}
              </dd>
            </div>
          ))}
          <div>
            <dt className="font-semibold">Current pay</dt>
            <dd>{facts.current_pay}</dd>
          </div>
          <div>
            <dt className="font-semibold">Documents available</dt>
            <dd>{documents.map(([name, value]) => `${name}: ${value}`).join(", ")}</dd>
          </div>
          <div>
            <dt className="font-semibold">Resignation acceptance copy</dt>
            <dd>{facts.resignation_acceptance}</dd>
          </div>
        </dl>
      </Section>

      <DecisionPanel report={report} onDecide={onDecide} />
      {report.join_stay ? <JoinStay section={report.join_stay} isShort={isShort} /> : null}
    </div>
  );
}
