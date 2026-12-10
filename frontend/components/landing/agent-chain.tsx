import { Band, BandHeading } from "./band";

const AGENTS = [
  { name: "Drishti", role: "Captures what the business and its function leaders need." },
  { name: "Bodha", role: "Reads the hiring manager’s view of the role." },
  { name: "Sutra", role: "Builds the assessment for this role alone." },
  { name: "Yukti", role: "Finds the candidates who fit." },
  { name: "Vaada", role: "Holds one natural conversation with each candidate." },
  { name: "Miti", role: "Weighs the evidence as it comes in." },
  { name: "Siddhi", role: "Writes the V-HINT Analysis." },
] as const;

/** Applied agentic AI: the seven agents, each with its one-line role. */
export function AgentsSection() {
  return (
    <Band tone="canvas" labelledBy="agents-title">
      <BandHeading id="agents-title" eyebrow="Applied agentic AI" title="Seven agents. One job each." />
      <ol className="mt-10 grid gap-4 min-[920px]:grid-cols-4">
        {AGENTS.map((agent) => (
          <li key={agent.name} className="rounded-xl border border-border bg-surface p-5">
            <span aria-hidden="true" className="block h-2.5 w-2.5 rounded-full bg-teal-600" />
            <p className="mt-4 text-subheading text-ink">{agent.name}</p>
            <p className="mt-2 text-sm text-ink">{agent.role}</p>
          </li>
        ))}
      </ol>
      <p className="mt-8 type-lead font-medium text-ink">
        Vivekium&rsquo;s agentic AI matches people to your business. You make the call.
      </p>
    </Band>
  );
}
