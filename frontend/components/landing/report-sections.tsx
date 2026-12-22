import { Band, BandHeading } from "./band";
import { ReportPreview } from "./report-preview";
import { EvidenceFlow, ParameterDiagram } from "./visuals";
import { AdditionalInsights } from "./why-sections";

const SAMPLE_TEXT = {
  job: "Understand role-related capabilities and relevant evidence.",
  function: "Understand relevant functional experience and contribution.",
  business: "Consider the relationship between an individual's experience and organisational context.",
  outcomes: "Examine relevant achievements and outcome-related evidence.",
};

const INSIGHTS = [
  [
    "Joining Prediction",
    "An insight into the likelihood of a candidate accepting and joining, presented to support planning and informed follow-up.",
  ],
  [
    "Stay Prediction",
    "A separate insight into considerations associated with the individual's likelihood of staying, with appropriate context and limitations.",
  ],
  [
    "Background Verification",
    "Relevant verification information and evidence presented as a decision consideration. Relevant verification information can be considered alongside other available evidence.",
  ],
] as const;

const TRUST = [
  {
    term: "Your applications stay yours",
    detail:
      "Your team sees the applications to your jobs and their V-HINT Analyses. No other company can see them. A candidate who agreed, in their profile declaration, to be matched with other companies' jobs can have their profile and resume considered for those jobs.",
  },
  {
    term: "Access set by role",
    detail: "Each person in your team sees what their work needs, from the recruiter to the CHRO.",
  },
  {
    term: "Reports tied to the job",
    detail:
      "Each V-HINT Analysis belongs to the job it was written for. When the job closes, its session recordings are deleted and its assessment records can no longer be viewed, except in a dispute. A V-HINT Analysis can still be downloaded for thirty days where the candidate agreed to downloads. The remaining assessment data for the job, reports included, is then deleted.",
  },
  {
    term: "Your people decide",
    detail: "Vivekium informs. Every decision about a candidate is made by your team.",
  },
] as const;

/** /report opens with what the report is, beside an illustrative one. */
export function ReportIntro() {
  return (
    <Band tone="canvas" labelledBy="report-title">
      <div className="grid gap-12 min-[1024px]:grid-cols-[minmax(0,.85fr)_minmax(0,1.15fr)] min-[1024px]:gap-16">
        <div>
          <h1 id="report-title" className="type-display text-ink">V-HINT Analysis</h1>
          <p className="mt-3 text-sm text-ink">Vivekium Human Intelligence Analysis</p>
          <p className="mt-6 text-lead-sm font-medium text-ink sm:text-lead">
            See beyond the profile. Understand the Human Intelligence.
          </p>
          <p className="mt-4 text-prose-lg text-ink">
            A structured decision-support report that brings together relevant insights about an individual in the
            context of an opportunity.
          </p>
          <h2 className="mt-12 font-display text-title text-ink">What the report brings together</h2>
          <p className="mt-3 text-prose-lg text-ink">
            V-HINT Analysis presents a broader view than a resume, conventional screening score or generic assessment.
            It helps organisations understand an individual&apos;s relevance, capabilities, potential contributions and
            important considerations in the context of an opportunity.
          </p>
          <p className="mt-3 text-prose-lg text-ink">
            A V-HINT Analysis is written after a candidate completes the assessment, once your company has locked the
            job&apos;s V-HINT settings.
          </p>
        </div>
        <ReportPreview
          className="self-start"
          parameters={SAMPLE_TEXT}
          heading={
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-display text-title-sm">Sample V-HINT Analysis</p>
                <span className="rounded-full border border-border px-3 py-0.5 text-body-sm">Sample</span>
              </div>
              <p className="mt-1 text-sm">Vivekium · Human Intelligence Analysis</p>
            </div>
          }
        >
          <dl className="mt-5 grid gap-3 border-t border-border pt-4 text-sm sm:grid-cols-2">
            <div>
              <dt>Evidence and observations</dt>
              <dd className="font-semibold">Included where applicable</dd>
            </div>
            <div>
              <dt>Suggested next step</dt>
              <dd className="font-semibold">Human-led review</dd>
            </div>
          </dl>
        </ReportPreview>
      </div>
    </Band>
  );
}

/** Four core parameters, one consolidated view, and three insights kept apart (V05). */
export function ParametersSection() {
  return (
    <Band tone="surface" labelledBy="parameters-title">
      <BandHeading id="parameters-title" title="The four core parameters and Overall Analysis">
        <p>
          The four parameters are Job-based Requirements, Functional Alignment, Business Match and Performance Outcomes.
          Overall Analysis brings the four together into a consolidated view, with supporting evidence and a suggested
          next step. Joining Prediction, Stay Prediction and Background Verification are presented separately as
          additional decision insights.
        </p>
      </BandHeading>
      <div className="mt-12">
        <ParameterDiagram />
      </div>
      <div className="mt-16">
        <AdditionalInsights id="report-insights-title" items={INSIGHTS} />
      </div>
    </Band>
  );
}

/** From evidence to a person's decision (V06). */
export function JudgementSection() {
  return (
    <Band tone="dark" labelledBy="report-assurance-title">
      <BandHeading id="report-assurance-title" title="Evidence and information assurance">
        <p>
          Relevant validation information may contribute to a broader understanding of the information available. The
          report presents relevant information and important considerations in context.
        </p>
      </BandHeading>
      <div className="mt-14">
        <EvidenceFlow />
      </div>
    </Band>
  );
}

/** What customers get for the care of their data. */
export function TrustSection() {
  return (
    <Band tone="canvas" labelledBy="trust-title">
      <BandHeading id="trust-title" title="Your data, handled with care">
        <p>
          Recruitment data is personal, and your candidates trust you with it. Vivekium is built so that your
          company keeps control of its applications, its reports and its decisions.
        </p>
      </BandHeading>
      <dl className="mt-12 grid gap-x-16 border-t border-border md:grid-cols-2">
        {TRUST.map(({ term, detail }) => (
          <div key={term} className="border-b border-border py-6">
            <dt className="font-display text-subheading text-ink">{term}</dt>
            <dd className="mt-2 text-prose-lg text-ink">{detail}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-8 text-prose-lg font-medium text-ink">
        Candidate data is handled with care, in line with India&apos;s Digital Personal Data Protection Act, 2023.
      </p>
    </Band>
  );
}
