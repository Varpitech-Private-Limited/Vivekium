import type { Metadata } from "next";

import { InvestmentSection } from "@/components/landing/investment-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/investment",
  title: "Investment",
  description: "Capacity for the reports you actually need.",
});

export default function InvestmentPage() {
  return (
    <main id="main">
      <InvestmentSection />
    </main>
  );
}
