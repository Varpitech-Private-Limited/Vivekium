"use client";

import { TiltedGridHero } from "@/components/ui/tilted-grid-hero";

// Drawn screens of the product, in the order a role moves through it. Words
// only: no score appears on any of them.
const SCREENS = [
  { src: "/landing/profile.svg", name: "Company Profile" },
  { src: "/landing/jd.svg", name: "Job Description" },
  { src: "/landing/swot.svg", name: "SWOT Analysis" },
  { src: "/landing/skills.svg", name: "Skills" },
  { src: "/landing/match.svg", name: "AI Match" },
  { src: "/landing/assessment.svg", name: "Assessment" },
  { src: "/landing/pipeline.svg", name: "Pipeline" },
];

const IMAGES = SCREENS.map(({ src, name }) => ({ src, alt: name }));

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
            Vivekium&rsquo;s agentic AI matches people to your business. You make the call.
          </h2>
          <p className="sr-only">
            The screens shown: {SCREENS.map((screen) => screen.name).join(", ")}.
          </p>
        </div>
      </TiltedGridHero>
    </section>
  );
}
