import type { Metadata } from "next";

import { AnalysisSection } from "@/components/landing/analysis-section";
import { JoinStaySection } from "@/components/landing/join-stay";
import { TrustSection } from "@/components/landing/trust-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/report",
  title: "V-HINT Analysis",
  description: "One analysis per candidate, in words your leaders can use.",
});

export default function ReportPage() {
  return (
    <main id="main">
      <AnalysisSection />
      <JoinStaySection />
      <TrustSection />
    </main>
  );
}
