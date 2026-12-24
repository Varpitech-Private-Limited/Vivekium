import type { Metadata } from "next";

import { ReportPage } from "@/components/site/v/report";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/report",
  title: "V-HINT Analysis: Sample Report",
  description: "See how one report shows the evidence, the reasons and the open questions for one job.",
});

export default function Page() {
  return (
    <main id="main">
      <ReportPage />
    </main>
  );
}
