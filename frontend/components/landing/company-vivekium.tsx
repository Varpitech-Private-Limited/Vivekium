import { Band } from "./band";

/**
 * About Vivekium on /company: the process, the four parameters, the five
 * levels, trust, and the candidate's five stages. The owner's locked copy,
 * word for word (LANDING_PAGE.md section 5).
 */

const STEPS = [
  "You tell us the business, the function and the role.",
  "You confirm the role. Nothing reaches a candidate until you do.",
  "Each candidate has one natural, tailor-made conversation, shaped to the role and to their own experience. No two conversations follow the same pattern.",
  "You receive one report, the V-HINT Analysis, in plain words.",
  "Past employers confirm experience and pay inside the same report.",
  "Your people read the evidence, challenge it and decide. AI informs. People decide.",
] as const;

const PARAMETERS = [
  {
    name: "Job-based requirements",
    checks: "Does the person meet what the role demands?",
    probing: "Each must-have is tested with real examples.",
  },
  {
    name: "Functional alignment",
    checks: "Do they fit the function's mandate and the leadership's expectations?",
    probing: "How they have worked in similar functions.",
  },
  {
    name: "Business match",
    checks: "Do they fit where the business is heading?",
    probing: "The sector, scale and pace they have worked in.",
  },
  {
    name: "Performance outcomes",
    checks: "What results can they deliver after joining, against what the role will be judged on?",
    probing: "Past results, and how they would deliver here.",
  },
] as const;

const LEVELS = [
  { name: "Junior", focus: "Execution", looksFor: "Skills, learning, reliability" },
  { name: "Managerial", focus: "Team delivery", looksFor: "Execution and people leadership" },
  { name: "Senior", focus: "Functional impact", looksFor: "Expertise, influence, outcomes" },
  { name: "Leadership", focus: "Enterprise change", looksFor: "Strategy, transformation, culture" },
  { name: "CXO", focus: "Business stewardship", looksFor: "Judgement, growth, governance" },
] as const;

const TRUST = [
  { title: "Notice and consent.", body: "Each candidate is told what the conversation is for and agrees before it begins." },
  { title: "Only what is relevant.", body: "We collect what bears on the role, and nothing more." },
  { title: "Controlled access.", body: "Access is by role." },
  { title: "Clear evidence.", body: "The report keeps apart what the candidate said, what was confirmed and what the AI read into it." },
  { title: "Human oversight.", body: "People review the report, challenge it and make the decision." },
] as const;

const STAGES = [
  { name: "Applied", means: "An acknowledgement" },
  { name: "In process", means: "A progress update" },
  { name: "Action needed", means: "A clear next step" },
  { name: "Decision", means: "The outcome, communicated" },
  { name: "Closed", means: "A respectful closure" },
] as const;

const NUMBER =
  "grid h-10 w-10 shrink-0 place-items-center rounded-full border border-teal-600 font-semibold text-teal-700";
const GROUP_TITLE = "font-display text-title text-ink";

export function VivekiumSteps() {
  return (
    <Band id="about-vivekium" tone="dark" labelledBy="about-vivekium-title">
      <div className="max-w-3xl">
        <h2 id="about-vivekium-title" className="font-sans type-eyebrow text-teal-700">About Vivekium</h2>
        <p className="mt-3 type-section-title text-ink">Acquire Human Intelligence. Autonomously.</p>
        <p className="mt-5 type-lead text-ink">
          Vivekium is a Human Intelligence Acquisition Autonomous Platform, built on applied agentic AI. It begins with your business, not with a CV.
        </p>
      </div>
      <ol aria-label="How Vivekium works" className="mt-10 grid gap-6 min-[920px]:grid-cols-3 xl:grid-cols-6">
        {STEPS.map((step, i) => (
          <li key={step} className="flex gap-4 border-border min-[920px]:flex-col min-[920px]:border-t min-[920px]:pt-5">
            <span aria-hidden="true" className={NUMBER}>{i + 1}</span>
            <p className="text-ink">{step}</p>
          </li>
        ))}
      </ol>
      <p className="mt-10 type-lead text-ink">
        Vivekium serves every level, from Junior to CXO, and works alongside your job boards, tracking system and interviews.
      </p>
    </Band>
  );
}

export function ParameterCards() {
  return (
    <Band tone="surface" labelledBy="company-parameters-title">
      <h3 id="company-parameters-title" className={GROUP_TITLE}>Four Parameters</h3>
      <ul aria-labelledby="company-parameters-title" className="mt-8 grid gap-5 min-[920px]:grid-cols-4">
        {PARAMETERS.map((parameter) => (
          <li key={parameter.name} className="rounded-xl border border-border bg-canvas p-6">
            <h4 className="text-subheading text-ink">{parameter.name}</h4>
            <p className="mt-4 text-ink">
              <span className="block type-eyebrow text-teal-700">Checks:</span> {parameter.checks}
            </p>
            <p className="mt-4 text-ink">
              <span className="block type-eyebrow text-teal-700">Probing questions:</span> {parameter.probing}
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-6 type-lead font-medium text-ink">An Overall analysis brings the four together.</p>
      <p className="mt-2 text-ink">Every parameter has its own probing questions.</p>

      <h3 id="company-levels-title" className={`mt-16 ${GROUP_TITLE}`}>One Platform for Every Level</h3>
      <ul aria-labelledby="company-levels-title" className="mt-8 grid gap-4 min-[920px]:grid-cols-5">
        {LEVELS.map((level) => (
          <li key={level.name} className="rounded-xl border border-border bg-canvas p-5">
            <h4 className="text-subheading text-ink">{level.name}</h4>
            <p className="mt-3 font-semibold text-teal-700">{level.focus}</p>
            <p className="mt-1 text-ink">{level.looksFor}</p>
          </li>
        ))}
      </ul>
      <p className="mt-6 max-w-3xl type-prose text-ink">
        The same four parameters and the Overall analysis apply at every level. What changes is what the conversation explores and what counts as strong evidence.
      </p>
    </Band>
  );
}

export function TrustAndCandidates() {
  return (
    <Band tone="canvas" labelledBy="company-trust-title">
      <h3 id="company-trust-title" className={GROUP_TITLE}>Trust and Data Protection</h3>
      <ul aria-labelledby="company-trust-title" className="mt-8 grid gap-x-10 gap-y-6 min-[920px]:grid-cols-3">
        {TRUST.map((point) => (
          <li key={point.title} className="border-t border-border pt-4">
            <h4 className="font-semibold text-ink">{point.title}</h4>
            <p className="mt-2 text-ink">{point.body}</p>
          </li>
        ))}
      </ul>
      <p className="mt-8 font-medium text-ink">Built around India&apos;s Digital Personal Data Protection Act, 2023.</p>

      <h3 id="company-stages-title" className={`mt-16 ${GROUP_TITLE}`}>Candidate Experience: Five Stages</h3>
      <ol aria-labelledby="company-stages-title" className="mt-8 grid min-[920px]:grid-cols-5">
        {STAGES.map((stage, i) => (
          <li
            key={stage.name}
            className="relative flex gap-4 pb-8 last:pb-0 min-[920px]:block min-[920px]:pb-0 min-[920px]:pr-4"
          >
            {i < STAGES.length - 1 ? (
              <span
                aria-hidden="true"
                className="absolute bottom-0 left-5 top-10 w-px bg-teal-600 min-[920px]:bottom-auto min-[920px]:left-10 min-[920px]:right-0 min-[920px]:top-5 min-[920px]:h-px min-[920px]:w-auto"
              />
            ) : null}
            <span aria-hidden="true" className={NUMBER}>{i + 1}</span>
            <div className="min-[920px]:mt-4">
              <h4 className="font-semibold text-ink">{stage.name}</h4>
              <p className="mt-1 text-ink">{stage.means}</p>
            </div>
          </li>
        ))}
      </ol>
      <p className="mt-8 text-ink">Messages and timing can be set to match the customer&apos;s own process.</p>
    </Band>
  );
}
