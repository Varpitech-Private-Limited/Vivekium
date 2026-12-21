import type { Metadata } from "next";

import { CtaBand } from "@/components/landing/home-sections";
import { Differentiators, LevelsSection, TeamSection, WhyIntro } from "@/components/landing/why-sections";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/why",
  title: "Why Vivekium",
  description:
    "Why companies choose Vivekium: a V-HINT Analysis for every candidate, built around what your business needs, for every level from Entry Level to CXO.",
});

export default function WhyPage() {
  return (
    <main id="main">
      <WhyIntro />
      <Differentiators />
      <LevelsSection />
      <TeamSection />
      <CtaBand />
    </main>
  );
}
