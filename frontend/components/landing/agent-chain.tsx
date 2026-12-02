"use client";

// The seven agents as a flat diagram that ends on a small report glyph.

const AGENTS = [
  { name: "Drishti", role: "Captures what the business and its function leaders need." },
  { name: "Bodha", role: "Reads the hiring manager’s view of the role." },
  { name: "Sutra", role: "Builds the assessment for this role alone." },
  { name: "Yukti", role: "Finds the candidates who fit." },
  { name: "Vaada", role: "Holds one natural conversation with each candidate." },
  { name: "Miti", role: "Weighs the evidence as it comes in." },
  { name: "Siddhi", role: "Writes the Vivekium Report." },
] as const;

function ReportGlyph() {
  return (
    <svg width="20" height="24" viewBox="0 0 20 24" aria-hidden="true" className="block">
      <path d="M1 1h12l6 6v16H1z" className="fill-surface stroke-teal-700" strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M13 1v6h6" fill="none" className="stroke-teal-700" strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M5 12h10M5 16h10M5 20h6" className="stroke-teal-700" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

export function AgentChain() {
  return (
    <ol
      className="relative grid list-none gap-10 min-[900px]:grid-cols-7 min-[900px]:gap-4"
    >
      {AGENTS.map((agent, i) => (
        <li
          key={agent.name}
          className="relative pl-10 min-[900px]:pl-0 min-[900px]:pt-12"
        >
          <span className="absolute left-0 top-0 grid h-5 w-5 place-items-center bg-canvas">
            {i === AGENTS.length - 1 ? (
              <ReportGlyph />
            ) : (
              <span className="h-2.5 w-2.5 rounded-full bg-teal-700" />
            )}
          </span>
          <p className="text-lg font-semibold text-heading">{agent.name}</p>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">{agent.role}</p>
        </li>
      ))}
    </ol>
  );
}
