import { Band, BandHeading } from "./band";
import { GradeMeter } from "./grade-visuals";
import { JOIN_STAY_FOOTNOTE, SAMPLE_CANDIDATES, type GradeWord, type JoinStaySample } from "./sample-analysis";

const POINTS = [
  "You choose how long you want the person to stay: 1, 2, 3, 5 years or your own number.",
  "We ask each candidate what keeps them in a job, and why they left past jobs.",
  "You see where the role fits what the candidate needs, and where it falls short.",
];

function GradeLine({ label, grade }: { label: string; grade: GradeWord }) {
  return (
    <p className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
      <span className="font-semibold text-ink">{label}</span>
      <GradeMeter grade={grade} />
    </p>
  );
}

/** The Join and Stay part of a sample analysis: two graded lines, then the facts behind them. */
export function JoinStayDetail({ sample }: { sample: JoinStaySample }) {
  return (
    <div className="grid gap-4 text-sm text-ink">
      <div>
        <GradeLine label="Likely to join" grade={sample.join.grade} />
        <p className="mt-1">{sample.join.paragraph}</p>
      </div>
      <div>
        <GradeLine label={`Likely to stay for ${sample.horizon}`} grade={sample.stay.grade} />
        <p className="mt-1">{sample.stay.paragraph}</p>
      </div>
      <p className="text-muted-foreground">{JOIN_STAY_FOOTNOTE}</p>
      <dl className="grid gap-3">
        <div>
          <dt className="text-muted-foreground">Top three drivers</dt>
          {sample.drivers.map((driver) => (
            <dd key={driver.name} className="font-medium">{`${driver.name}: ${driver.fit}`}</dd>
          ))}
        </div>
        <div>
          <dt className="text-muted-foreground">Tenure pattern</dt>
          <dd className="font-medium">{sample.tenure.pattern}</dd>
          <dd className="text-teal-700">{sample.tenure.source}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Reasons for leaving</dt>
          <dd className="font-medium">{sample.leaving}</dd>
          <dd className="text-muted-foreground">As the candidate stated them. Not verified.</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Next-round questions</dt>
          <dd>
            <ul className="grid list-disc gap-1 pl-5">
              {sample.questions.map((question) => (
                <li key={question}>{question}</li>
              ))}
            </ul>
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** The new block on /report, with a drawn picture of the two lines. */
export function JoinStaySection() {
  const sample = SAMPLE_CANDIDATES[0].joinStay!;
  return (
    <Band id="join-and-stay" tone="surface" labelledBy="join-stay-title">
      <div className="grid items-center gap-10 min-[920px]:grid-cols-[1.15fr_.85fr] min-[920px]:gap-16">
        <div>
          <BandHeading
            id="join-stay-title"
            title="Will they join? Will they stay?"
            lead="Every V-HINT Analysis shows how likely the person is to join, and how likely to stay for the years you choose. You set the years. We grade both in words, using what the candidate told us. It is a guide for your decision, not a promise."
          />
          <ul className="mt-6 grid list-disc gap-2 pl-5 type-prose text-ink">
            {POINTS.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </div>
        <figure className="grid gap-4 rounded-xl border border-border bg-canvas p-5 sm:p-6">
          <figcaption className="type-eyebrow text-teal-700">Join and Stay</figcaption>
          <GradeLine label="Likely to join" grade={sample.join.grade} />
          <GradeLine label={`Likely to stay for ${sample.horizon}`} grade={sample.stay.grade} />
          <p className="border-t border-border pt-4 text-sm text-muted-foreground">{JOIN_STAY_FOOTNOTE}</p>
        </figure>
      </div>
    </Band>
  );
}
