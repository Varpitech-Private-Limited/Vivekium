import type { Metadata } from "next";

import { AgentsSection } from "@/components/landing/agent-chain";
import { ContrastSection } from "@/components/landing/contrast-section";
import { OutcomesSection, ParametersSection } from "@/components/landing/parameters-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/why",
  title: "Why Vivekium",
  description: "Most systems rank people. You still have to know them.",
});

export default function WhyPage() {
  return (
    <main id="main">
      <ContrastSection />
      <ParametersSection />
      <OutcomesSection />
      <AgentsSection />
    </main>
  );
}
