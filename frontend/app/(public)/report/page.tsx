import type { Metadata } from "next";

import { CtaBand } from "@/components/landing/home-sections";
import {
  ParametersSection,
  ReportDistinctions,
  ReportIntro,
  TrustSection,
} from "@/components/landing/report-sections";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/report",
  title: "V-HINT Analysis",
  description:
    "The V-HINT Analysis: the Overall analysis, four parameters, the facts for the decision, Join and Stay and background verification status for every candidate.",
});

export default function ReportPage() {
  return (
    <main id="main">
      <ReportIntro />
      <ParametersSection />
      <ReportDistinctions />
      <TrustSection />
      <CtaBand />
    </main>
  );
}
