import { GradeMeter } from "./grade-visuals";
import { Band, BandHeading } from "./band";
import { GRADE_WORDS, PARAMETERS } from "./sample-analysis";

const READS: Record<(typeof PARAMETERS)[number]["key"], string> = {
  job: "Qualification, experience, responsibilities and the skills the job needs.",
  function: "Depth in the function and how the candidate works with its people.",
  business: "Fit with your kind of business, its priorities and the way it works.",
  outcomes: "Whether the candidate has reached outcomes like the ones this role is judged on.",
};

/** Four parameters: how a person is read, and the Overall analysis above them. */
export function ParametersSection() {
  return (
    <Band tone="dark" labelledBy="parameters-title">
      <BandHeading
        id="parameters-title"
        eyebrow="Four parameters"
        title="Each candidate is read the way your leaders would read them."
      />
      <ol className="mt-10 grid gap-5 min-[920px]:grid-cols-2">
        {PARAMETERS.map((parameter) => (
          <li key={parameter.key} className="rounded-xl border border-border bg-surface p-6">
            <p className="type-eyebrow text-teal-700">{parameter.source}</p>
            <h3 className="mt-2 text-subheading text-ink">{parameter.name}</h3>
            <p className="mt-3 type-prose text-ink">{READS[parameter.key]}</p>
          </li>
        ))}
      </ol>
      <div className="mt-5 grid gap-6 rounded-xl border border-border p-6 min-[920px]:grid-cols-[1fr_auto] min-[920px]:items-center">
        <div>
          <h3 className="text-subheading text-ink">Overall analysis</h3>
          <p className="mt-2 type-prose text-ink">
            The first thing you read. One chart and one phrase in words, with a suggestion for the next round.
          </p>
        </div>
        <ul className="grid gap-2" aria-label="Grade words">
          {GRADE_WORDS.map((word) => (
            <li key={word}>
              <GradeMeter grade={word} />
            </li>
          ))}
        </ul>
      </div>
    </Band>
  );
}
