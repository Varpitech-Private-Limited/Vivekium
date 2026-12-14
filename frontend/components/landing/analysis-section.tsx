"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { Band, BandHeading } from "./band";
import { GradeMeter } from "./grade-visuals";
import { JoinStayDetail } from "./join-stay";
import { OverallCard } from "./landing-hero";
import { PARAMETERS, SAMPLE_CANDIDATES, type SampleCandidate } from "./sample-analysis";

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-border pt-5 first:border-t-0 first:pt-0">
      <h4 className="type-eyebrow text-teal-700">{title}</h4>
      <div className="mt-3">{children}</div>
    </section>
  );
}

/** The right-hand card: parameters, probing questions, facts, the decision, Join and Stay, then BGV. */
function DetailCard({ candidate }: { candidate: SampleCandidate }) {
  return (
    <article className="grid gap-5 rounded-xl border border-border bg-surface p-5 sm:p-6">
      <Block title="Four parameters">
        <ul className="grid gap-4">
          {PARAMETERS.map((parameter) => (
            <li key={parameter.key}>
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                <span className="font-semibold text-ink">{parameter.name}</span>
                <GradeMeter grade={candidate.grades[parameter.key].grade} />
              </div>
              <p className="mt-1 text-sm text-ink">{candidate.grades[parameter.key].remark}</p>
            </li>
          ))}
        </ul>
      </Block>
      <Block title="Probing questions">
        <ul className="grid list-disc gap-2 pl-5 text-sm text-ink">
          {candidate.questions.map((question) => (
            <li key={question}>{question}</li>
          ))}
        </ul>
      </Block>
      <Block title="Facts for the decision">
        <dl className="grid gap-2 text-sm">
          {candidate.facts.map((fact) => (
            <div key={fact.label} className="flex flex-wrap justify-between gap-x-4 gap-y-1">
              <dt className="text-muted-foreground">{fact.label}</dt>
              <dd className="font-medium text-ink">{fact.value}</dd>
            </div>
          ))}
        </dl>
      </Block>
      <Block title="Decision">
        <p className="text-sm text-ink">{candidate.decision}</p>
      </Block>
      {candidate.joinStay ? (
        <Block title="Join and Stay">
          <JoinStayDetail sample={candidate.joinStay} />
        </Block>
      ) : null}
      <Block title="Background verification">
        <p className="text-sm font-semibold text-ink">{candidate.bgv.day}</p>
        <dl className="mt-2 grid gap-2 text-sm">
          {candidate.bgv.replies.map((reply) => (
            <div key={reply.employer} className="flex flex-wrap justify-between gap-x-4 gap-y-1">
              <dt className="text-muted-foreground">{reply.employer}</dt>
              <dd className="font-medium text-ink">{reply.status}</dd>
            </div>
          ))}
        </dl>
      </Block>
    </article>
  );
}

/** V-HINT Analysis (/report): two fictional candidates, switched with tabs. */
export function AnalysisSection() {
  return (
    <Band id="report" tone="dark" labelledBy="report-title">
      <BandHeading
        as="h1"
        id="report-title"
        eyebrow="V-HINT Analysis"
        title="One analysis per candidate, in words your leaders can use."
      />
      <Tabs defaultValue={SAMPLE_CANDIDATES[0].id} className="mt-10">
        <TabsList aria-label="Sample candidates" className="h-auto flex-wrap border border-border bg-transparent">
          {SAMPLE_CANDIDATES.map((candidate) => (
            <TabsTrigger
              key={candidate.id}
              value={candidate.id}
              className="min-h-11 px-4 text-ink data-[state=active]:bg-surface data-[state=active]:text-ink data-[state=active]:shadow-none"
            >
              {candidate.name}
            </TabsTrigger>
          ))}
        </TabsList>
        {SAMPLE_CANDIDATES.map((candidate) => (
          <TabsContent key={candidate.id} value={candidate.id} className="mt-6">
            <div className="grid items-start gap-5 min-[920px]:grid-cols-[.9fr_1.1fr]">
              <div className="grid gap-5">
                <OverallCard candidate={candidate} label="Overall analysis · Sample" />
                <div className="rounded-xl border border-border p-5 text-sm sm:p-6">
                  <p className="text-ink">{candidate.summary}</p>
                  <p className="mt-3 text-ink">
                    <span className="font-semibold">Where to focus: </span>
                    {candidate.focus}
                  </p>
                </div>
              </div>
              <DetailCard candidate={candidate} />
            </div>
          </TabsContent>
        ))}
      </Tabs>
      <p className="mt-6 text-sm text-muted-foreground">
        Fictional candidates and sample wording. V-HINT gives an indication. People make the decision.
      </p>
    </Band>
  );
}
