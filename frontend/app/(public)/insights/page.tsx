import type { Metadata } from "next";

import { InsightsListPage } from "@/components/site/v/insights";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/insights",
  title: "Insights | Vivekium",
  description: "Clear thinking on people, business and Applied AI, from Humalligence Lab.",
});

export default function Page() {
  return (
    <main id="main">
      <InsightsListPage />
    </main>
  );
}
