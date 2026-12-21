import type { Metadata } from "next";
import Link from "next/link";

import { CtaBand } from "@/components/landing/home-sections";
import { JudgementSection, ParametersSection, ReportIntro, TrustSection } from "@/components/landing/report-sections";
import { Button } from "@/components/ui/button";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/report",
  title: "V-HINT Analysis",
  description:
    "A structured decision-support report that brings together relevant insights about an individual in the context of an opportunity.",
});

export default function ReportPage() {
  return (
    <main id="main">
      <ReportIntro />
      <ParametersSection />
      <JudgementSection />
      <TrustSection />
      <CtaBand>
        <Button asChild size="xl">
          <Link href="/demo">Request a V-HINT walkthrough</Link>
        </Button>
      </CtaBand>
    </main>
  );
}
