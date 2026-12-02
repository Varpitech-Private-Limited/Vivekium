const STEPS = [
  { y: 40, label: "A role" },
  { y: 150, label: "The agents" },
  { y: 260, label: "A Report" },
] as const;

/**
 * A flat graphic for the Book Demo page: three steps joined by a line.
 * Decorative, so hidden from assistive technology; the page text carries the
 * meaning.
 */
export function DemoFlow() {
  const top = STEPS[0].y;
  const bottom = STEPS[2].y;

  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 300 300"
      className="mx-auto h-auto w-full max-w-xs"
    >
      <line
        x1={40}
        x2={40}
        y1={top}
        y2={bottom}
        className="stroke-teal-600"
        strokeWidth={3}
        strokeLinecap="round"
      />
      {STEPS.map((step, i) => (
        <g key={step.label}>
          <circle
            cx={40}
            cy={step.y}
            r={22}
            className="fill-surface stroke-brand-600"
            strokeWidth={3}
          />
          <text
            x={40}
            y={step.y}
            textAnchor="middle"
            dominantBaseline="central"
            className="fill-ink text-base font-semibold"
          >
            {i + 1}
          </text>
          <text x={82} y={step.y} dominantBaseline="central" className="fill-ink text-lg font-medium">
            {step.label}
          </text>
        </g>
      ))}
    </svg>
  );
}
