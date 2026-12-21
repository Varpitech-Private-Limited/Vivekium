import * as React from "react";
import Link from "next/link";
import { ArrowDown, ArrowRight, FileSearch, UserCheck, Waypoints } from "lucide-react";

import { cn } from "@/lib/utils";

/** A square standing on its corner: `r` is half its width. */
const diamond = (cx: number, cy: number, r: number) =>
  `${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}`;

const range = (count: number) => Array.from({ length: count }, (_, i) => i);

/** The four plates around the core: where each sits and which way it faces. */
const PLATES = [
  { id: "requirements", cx: 320, cy: 152, dx: 0, dy: -1, solid: true },
  { id: "function", cx: 488, cy: 320, dx: 1, dy: 0, solid: false },
  { id: "business", cx: 320, cy: 488, dx: 0, dy: 1, solid: true },
  { id: "outcomes", cx: 152, cy: 320, dx: -1, dy: 0, solid: false },
] as const;

/** Each plate's own drawing, so the four dimensions read as four kinds of thing. */
function PlatePattern({ index }: { index: number }) {
  if (index === 0) {
    return range(9).map((i) => (
      <React.Fragment key={i}>
        <line x1={204 + i * 29} y1={30} x2={204 + i * 29} y2={274} />
        <line x1={200} y1={36 + i * 29} x2={440} y2={36 + i * 29} />
      </React.Fragment>
    ));
  }
  if (index === 1) return range(9).map((i) => <circle key={i} cx={370} cy={320} r={34 + i * 24} />);
  if (index === 2) {
    const nodes = [[320, 420], [268, 470], [372, 470], [236, 488], [320, 510], [404, 488], [286, 552], [354, 552]];
    const links = [[0, 1], [0, 2], [1, 3], [1, 4], [2, 4], [2, 5], [4, 6], [4, 7]];
    return (
      <>
        {links.map(([a, b]) => (
          <line key={`${a}${b}`} x1={nodes[a][0]} y1={nodes[a][1]} x2={nodes[b][0]} y2={nodes[b][1]} />
        ))}
        {nodes.map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r={6} className="fill-ink" />)}
      </>
    );
  }
  return range(11).map((i) => (
    <line key={i} x1={48 + i * 21} y1={440} x2={48 + i * 21} y2={396 - i * 16} strokeWidth={i % 2 ? 1.5 : 5} />
  ));
}

/**
 * V01, the cover of `/`: the brand mark's own idea, four directions around one
 * point, drawn at the size of a building plan. No words inside it.
 */
export function HeroArt({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 640 640"
      role="img"
      aria-label="Four distinct dimensions of intelligence arranged around one connected core"
      className={cn("block h-auto w-full", className)}
    >
      <defs>
        {PLATES.map((p) => (
          <clipPath key={p.id} id={`plate-${p.id}`}>
            <polygon points={diamond(p.cx, p.cy, 118)} />
          </clipPath>
        ))}
      </defs>
      <g fill="none" className="stroke-ink" strokeWidth="1">
        <polygon points={diamond(320, 320, 318)} opacity="0.35" />
        <circle cx="320" cy="320" r="238" opacity="0.35" />
        <path d="M320 2V638M2 320H638" opacity="0.35" strokeDasharray="2 7" />
        <path d="M438 152L488 202M488 438L438 488M202 488L152 438M152 202L202 152" />
        {PLATES.map((p) =>
          [14, 28].map((step) => (
            <polygon
              key={`${p.id}${step}`}
              points={diamond(p.cx + p.dx * step, p.cy + p.dy * step, 118)}
              opacity={step === 14 ? 0.7 : 0.4}
            />
          )),
        )}
      </g>
      {PLATES.map((p, i) => (
        <g key={p.id}>
          <polygon
            points={diamond(p.cx, p.cy, 118)}
            className={cn("stroke-ink", p.solid ? "fill-ink" : "fill-surface")}
            strokeWidth="1.5"
          />
          <g
            clipPath={`url(#plate-${p.id})`}
            fill="none"
            className={p.solid ? "stroke-canvas" : "stroke-ink"}
            strokeWidth="1.25"
          >
            <PlatePattern index={i} />
          </g>
        </g>
      ))}
      <g className="stroke-teal-600" strokeWidth="2.5">
        {PLATES.map((p) => (
          <line key={p.id} x1={320} y1={320} x2={p.cx - p.dx * 60} y2={p.cy - p.dy * 60} />
        ))}
      </g>
      {PLATES.map((p) => (
        <circle key={p.id} cx={p.cx - p.dx * 60} cy={p.cy - p.dy * 60} r="6" className="fill-teal-600" />
      ))}
      <circle cx="320" cy="320" r="50" className="fill-canvas stroke-ink" strokeWidth="1.5" />
      <circle cx="320" cy="320" r="36" fill="none" className="stroke-teal-600" strokeWidth="1.5" />
      <circle cx="320" cy="320" r="20" className="fill-teal-600" />
    </svg>
  );
}

/** Beside "People are more than profiles": loose profiles, then one person read in context. */
export function ContextArt({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 520 300"
      role="img"
      aria-label="Separate profile cards on one side; on the other, one person seen within the rings of an organisation's context"
      className={cn("block h-auto w-full", className)}
    >
      <g fill="none" className="stroke-ink" strokeWidth="1.5">
        {range(4).map((i) => (
          <g key={i} transform={`translate(${i % 2 ? 96 : 8} ${i < 2 ? 34 : 158})`} opacity="0.65">
            <rect width="74" height="104" rx="4" />
            <circle cx="37" cy="32" r="12" />
            <path d="M16 62H58M16 74H58M16 86H42" />
          </g>
        ))}
        <path d="M196 150H252M242 141L252 150L242 159" />
        {[44, 82, 122].map((r) => <circle key={r} cx="392" cy="150" r={r} />)}
        <path d="M392 28V106M392 194V272M270 150H348M436 150H514" />
      </g>
      <g className="fill-ink">
        {[[392, 68], [474, 150], [392, 232], [310, 150]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r="6" />)}
      </g>
      <circle cx="392" cy="150" r="20" className="fill-teal-600" />
    </svg>
  );
}

/** V03, above each column of the comparison: loose tasks, or one connected view. */
export function ActivityGlyph({ connected }: { connected: boolean }) {
  const boxes = connected
    ? [[4, 8], [4, 52], [132, 8], [132, 52]]
    : [[4, 20], [44, 48], [84, 10], [124, 44], [146, 4]];
  return (
    <svg viewBox="0 0 180 84" aria-hidden="true" className="mb-4 hidden h-20 w-auto md:block">
      {connected ? (
        <path d="M48 20L90 42L48 64M132 20L90 42L132 64" fill="none" className="stroke-teal-600" strokeWidth="2" />
      ) : null}
      {boxes.map(([x, y]) => (
        <rect
          key={`${x}${y}`}
          x={x}
          y={y}
          width={connected ? 44 : 30}
          height={connected ? 24 : 22}
          rx="3"
          fill="none"
          className="stroke-ink"
          strokeWidth="1.5"
          strokeDasharray={connected ? undefined : "4 4"}
        />
      ))}
      {connected ? <circle cx="90" cy="42" r="12" className="fill-teal-600" /> : null}
    </svg>
  );
}

const PARAMETERS = [
  ["Job-based Requirements", "Relevant understanding of the capabilities and experience associated with the opportunity."],
  ["Functional Alignment", "Relevant functional experience and the contribution an individual may bring to the work."],
  ["Business Match", "Consideration of the individual's experience in the context of the organisation and its direction."],
  ["Performance Outcomes", "Relevant achievements, contributions and outcome-related evidence."],
] as const;

/** V05: four core parameters running into one consolidated view. */
export function ParameterDiagram() {
  return (
    <figure aria-label="The four core parameters come together in Overall Analysis">
      <dl className="grid md:grid-cols-4">
        {PARAMETERS.map(([name, detail]) => (
          <div
            key={name}
            className="border-t-2 border-ink py-6 max-md:border-l-0 md:border-l md:border-l-border md:px-6 md:first:border-l-0 md:first:pl-0"
          >
            <dt className="font-display text-title-sm text-ink">{name}</dt>
            <dd className="mt-3 text-ink">{detail}</dd>
          </div>
        ))}
      </dl>
      <svg
        viewBox="0 0 800 72"
        preserveAspectRatio="none"
        aria-hidden="true"
        className="hidden h-16 w-full md:block"
      >
        {[100, 300, 500, 700].map((x) => (
          <path
            key={x}
            d={`M${x} 0V24Q${x} 36 ${x < 400 ? x + 12 : x - 12} 36H400V72`}
            fill="none"
            className="stroke-teal-600"
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </svg>
      <ArrowDown aria-hidden="true" className="mx-auto my-3 h-6 w-6 text-teal-700 md:hidden" />
      <figcaption className="rounded-xl bg-ink px-6 py-6 text-center font-display text-title text-canvas">
        Overall Analysis
      </figcaption>
    </figure>
  );
}

const EVIDENCE_STEPS = [
  { icon: FileSearch, label: "Information and evidence" },
  { icon: Waypoints, label: "Structured V-HINT insights" },
  { icon: UserCheck, label: "Authorised human review and decision" },
] as const;

/** V06: what is gathered, what the report makes of it, and who decides. */
export function EvidenceFlow() {
  return (
    <ol aria-label="From evidence to a human decision" className="grid gap-3 md:grid-cols-3 md:gap-0">
      {EVIDENCE_STEPS.map(({ icon: Icon, label }, i) => {
        const last = i === EVIDENCE_STEPS.length - 1;
        return (
          <li key={label} className="relative grid justify-items-center gap-3 md:pr-14 md:last:pr-0">
            <div
              className={cn(
                "flex w-full items-center gap-4 rounded-xl border px-5 py-6 md:min-h-[8.5rem] md:flex-col md:items-start md:justify-between",
                last ? "border-teal-600 bg-surface" : "border-border",
              )}
            >
              <Icon aria-hidden="true" className={cn("h-7 w-7 shrink-0", last ? "text-teal-700" : "text-ink")} strokeWidth={1.5} />
              <span className="font-display text-heading text-ink">{label}</span>
            </div>
            {last ? null : (
              <>
                <ArrowDown aria-hidden="true" className="h-5 w-5 text-ink md:hidden" />
                <ArrowRight aria-hidden="true" className="absolute right-4 top-1/2 hidden h-6 w-6 -translate-y-1/2 text-ink md:block" />
              </>
            )}
          </li>
        );
      })}
    </ol>
  );
}

const LINEAGE = [
  { name: "Varpitech", role: "The company", href: "/company" },
  { name: "Humalligence", role: "People & Business Solutions Lab", href: "/humalligence" },
  { name: "Vivekium", role: "First major product", href: "/why" },
] as const;

/** V08: the company, the lab, and what has come out of it so far. The open ring is what comes next. */
export function Lineage({ current }: { current: "/company" | "/humalligence" }) {
  return (
    <ol aria-label="Varpitech, Humalligence and Vivekium" className="md:grid md:grid-cols-[1fr_1fr_1fr_auto]">
      {LINEAGE.map((item, i) => (
        <li key={item.name} className="relative flex gap-5 pb-8 md:block md:pb-0 md:pr-8">
          <span
            aria-hidden="true"
            className="absolute bottom-0 left-[0.6875rem] top-6 w-px bg-ink md:bottom-auto md:left-6 md:right-0 md:top-3 md:h-px md:w-auto"
          />
          <span
            aria-hidden="true"
            className={cn(
              "relative mt-1 block h-6 w-6 shrink-0 rounded-full border-2 md:mt-0",
              i === LINEAGE.length - 1 ? "border-teal-600 bg-teal-600" : "border-ink bg-canvas",
            )}
          />
          <div className="md:mt-5">
            {item.href === current ? (
              <span className="font-display text-title text-ink">{item.name}</span>
            ) : (
              <Link
                href={item.href}
                className="rounded-sm font-display text-title text-ink underline decoration-1 underline-offset-4 hover:decoration-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {item.name}
              </Link>
            )}
            <p className="mt-1 text-ink">{item.role}</p>
          </div>
        </li>
      ))}
      <li aria-hidden="true" className="h-6 w-6 rounded-full border-2 border-dashed border-ink" />
    </ol>
  );
}

/** V09: organisations of different shapes on one ground line, joined at one point. Nobody's logo. */
export function OrganisationsArt({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 480 360" aria-hidden="true" className={cn("block h-auto w-full", className)}>
      <g fill="none" className="stroke-ink" strokeWidth="1.5">
        <path d="M4 332H476" />
        <path d="M28 332V212H108V332M28 238H108M28 264H108M28 290H108M68 212V332" />
        <path d="M132 332V148H204V332M150 148V332M168 148V332M186 148V332" />
        <path d="M228 332V240L258 214V240L288 214V240L318 214V332M246 332V284H300V332" />
        <path d="M342 332V176L394 146L446 176V332M342 176H446M368 332V206M394 332V206M420 332V206" />
      </g>
      <g fill="none" className="stroke-teal-600" strokeWidth="2">
        <path d="M68 212V96L240 52M168 148V96L240 52M273 226V96L240 52M394 146V96L240 52" />
      </g>
      {[[68, 212], [168, 148], [273, 226], [394, 146]].map(([x, y]) => (
        <circle key={x} cx={x} cy={y} r="5" className="fill-ink" />
      ))}
      <circle cx="240" cy="48" r="30" className="fill-canvas stroke-ink" strokeWidth="1.5" />
      <circle cx="240" cy="48" r="13" className="fill-teal-600" />
    </svg>
  );
}
