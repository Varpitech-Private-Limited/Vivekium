import type { Metadata } from "next";

import { CtaBand } from "@/components/landing/home-sections";
import {
  Differentiators,
  HowItWorks,
  LevelsSection,
  RelevanceSection,
  TeamSection,
  WhyActions,
  WhyIntro,
  WhyJudgement,
} from "@/components/landing/why-sections";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/why",
  title: "Why Vivekium",
  description:
    "Vivekium brings a broader Human Intelligence perspective to decisions about people, beyond profiles, keywords and isolated assessments.",
});

export default function WhyPage() {
  return (
    <main id="main">
      <WhyIntro />
      <Differentiators />
      <RelevanceSection />
      <HowItWorks />
      <WhyJudgement />
      <LevelsSection />
      <TeamSection />
      <CtaBand>
        <WhyActions />
      </CtaBand>
    </main>
  );
}
