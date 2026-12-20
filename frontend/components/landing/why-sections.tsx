import { Band, BandHeading } from "./band";
import { CompareTable } from "./compare-table";
import { TeamTabs } from "./team-tabs";

const DIFFERENTIATORS = [
  {
    title: "It starts with your business, not a CV",
    body: "Most tools compare a CV with a job description. Vivekium starts from what your business, your function and the role need, now and in the next few years, and reads every candidate against that. The result is a shortlist built for your company rather than for a keyword list.",
  },
  {
    title: "A report your leaders can act on",
    body: "The V-HINT Analysis replaces screening notes, CV summaries and scattered interview feedback with one clear account of each candidate. A CEO, a functional head and a recruiter read the same report and reach the decision together.",
  },
  {
    title: "Every candidate assessed for the role",
    body: "Each candidate's V-HINT Analysis is unique to that person and to the role. Nobody sits a generic test: the assessment is built for the position and its level, so what you learn about a candidate is what matters for this appointment.",
  },
  {
    title: "Consistent across the whole shortlist",
    body: "Every candidate is graded on the same four parameters with the same scale. Your leaders can compare a shortlist fairly, see where candidates differ, and spend interview time on the questions that separate them.",
  },
  {
    title: "Background verification in the same place",
    body: "The background verification status of each candidate is part of the report. Your team no longer runs checks in a separate process after an offer has gone out.",
  },
  {
    title: "Your people stay in charge",
    body: "Your team confirms every role before a candidate sees it and makes every decision. Vivekium informs; it never decides for you.",
  },
] as const;

const LEVELS = [
  [
    "Entry Level",
    "Learning the work and delivering tasks well under guidance.",
    "Foundations, the ability to learn, reliability and readiness for the role.",
  ],
  [
    "Junior",
    "Owning defined pieces of work and delivering them on time.",
    "Skills in practice, quality of delivery and growth so far.",
  ],
  [
    "Managerial",
    "Delivering through a team and running a part of the function.",
    "Execution, people leadership and results against targets.",
  ],
  [
    "Leadership",
    "Shaping a function and leading change across teams.",
    "Strategy, transformation, influence and the culture the person builds.",
  ],
  [
    "CXO",
    "Stewarding the business with the Board and the leadership team.",
    "Judgement, growth, governance and fit with where the business is heading.",
  ],
] as const;

/** /why opens with the case for Vivekium. */
export function WhyIntro() {
  return (
    <Band tone="canvas" labelledBy="why-title">
      <BandHeading as="h1" id="why-title" title="Why companies choose Vivekium">
        <p>
          Filling a role well is one of the most consequential decisions a company makes, and one of the least
          supported. Recruitment tools rank people on keywords and leave your leaders to work out who the person
          really is. Vivekium is a Human Intelligence Acquisition platform, by Applied Agentic AI, that gives your
          leaders that understanding before any interview.
        </p>
        <p>
          Your company gets a clear, consistent V-HINT Analysis for every candidate who moves forward, built
          around what your business needs rather than what a CV happens to say.
        </p>
      </BandHeading>
    </Band>
  );
}

/** What sets Vivekium apart: a sticky heading beside a ruled list. */
export function Differentiators() {
  return (
    <Band tone="surface" labelledBy="apart-title">
      <div className="grid gap-10 min-[1024px]:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] min-[1024px]:gap-16">
        <div className="min-[1024px]:sticky min-[1024px]:top-24 min-[1024px]:self-start">
          <h2 id="apart-title" className="type-section-title text-ink">
            What sets Vivekium apart
          </h2>
          <p className="mt-6 text-prose-lg text-ink">
            Six reasons companies use Vivekium for the appointments that matter most to them.
          </p>
        </div>
        <ul className="border-t border-border">
          {DIFFERENTIATORS.map((item) => (
            <li key={item.title} className="border-b border-border py-8">
              <h3 className="font-display text-title text-ink">{item.title}</h3>
              <p className="mt-3 text-prose-lg text-ink">{item.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </Band>
  );
}

/** The five job levels as a ladder. */
export function LevelsSection() {
  return (
    <Band tone="canvas" labelledBy="levels-title">
      <BandHeading id="levels-title" title="Built for every level, from Entry Level to CXO">
        <p>
          The same four parameters and the Overall analysis apply at every level, so your company has one
          consistent way of reading candidates across the organisation. What changes from level to level is what
          the role is accountable for and what counts as strong evidence. A graduate is not assessed like a
          business head, and a business head is not assessed like a graduate.
        </p>
      </BandHeading>
      <div className="mt-12">
        <CompareTable
          caption="The five job levels"
          columns={["Level", "What the role carries", "What the V-HINT Analysis brings forward"]}
          rows={LEVELS}
        />
      </div>
    </Band>
  );
}

/** The team's week with Vivekium, one tab per role. */
export function TeamSection() {
  return (
    <Band tone="surface" labelledBy="team-week-title">
      <BandHeading id="team-week-title" title="What your team's week looks like with Vivekium">
        <p>
          Vivekium changes the work of everyone involved in filling a role. Choose a role to see what changes for
          them.
        </p>
      </BandHeading>
      <TeamTabs />
    </Band>
  );
}
