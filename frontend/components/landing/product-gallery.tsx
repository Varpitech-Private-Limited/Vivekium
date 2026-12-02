"use client";

import { TiltedGridHero } from "@/components/ui/tilted-grid-hero";

// Drawn screens of the product, in the order a role moves through it. Words
// only: no score and no report appears on any of them.
const SCREENS = [
  { src: "/landing/profile.svg", name: "Company Profile" },
  { src: "/landing/jd.svg", name: "Job Description" },
  { src: "/landing/swot.svg", name: "SWOT Analysis" },
  { src: "/landing/skills.svg", name: "Skills" },
  { src: "/landing/match.svg", name: "AI Match" },
  { src: "/landing/assessment.svg", name: "Tatva Assessment" },
  { src: "/landing/pipeline.svg", name: "Pipeline" },
];

const IMAGES = SCREENS.map(({ src, name }) => ({ src, alt: name }));

const STAGES = [
  {
    title: "Define the work",
    body: "Your company profile, the job description, a SWOT of the role and the skills that matter. Vivekium AI drafts them. Your team edits and locks them.",
  },
  {
    title: "Find the people",
    body: "Applications and your own databank, read against the same locked skills, so every name is compared with the work and not with a keyword.",
  },
  {
    title: "Hear each one out",
    body: "One proctored, timed conversation for every candidate, answered by typing or speaking, with follow-ups where an answer needs them.",
  },
  {
    title: "Decide in words",
    body: "Ratings are words, each resting on what the candidate actually said or did. Vivekium informs the decision. People make it.",
  },
];

export function ProductGallery() {
  return (
    <section id="gallery" className="bg-navy-900 text-white">
      <TiltedGridHero
        images={IMAGES}
        speed={6}
        tileHeight={34}
        axis={68}
        curve={62}
        className="h-[38rem] w-full lg:h-[46rem]"
      >
        <div className="relative z-10 px-6 pt-16 text-center lg:pt-20">
          <h2 className="type-section-title mx-auto max-w-3xl text-white">
            Everything between the role and the offer.
          </h2>
          <p className="type-lead mx-auto mt-5 text-white/80">
            One workspace carries a hire from your first description of the work to the day
            someone decides. The agents prepare each step. Your people stay in charge of it.
          </p>
          <p className="sr-only">
            The screens shown: {SCREENS.map((screen) => screen.name).join(", ")}.
          </p>
        </div>
      </TiltedGridHero>
      <ol className="mx-auto grid max-w-6xl px-6 pb-20 sm:grid-cols-2 lg:grid-cols-4 lg:px-10">
        {STAGES.map((stage) => (
          <li key={stage.title} className="border-t border-white/25 py-6 pr-6">
            <h3 className="text-lg font-medium text-white">{stage.title}</h3>
            <p className="mt-3 text-sm leading-6 text-white/75">{stage.body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
