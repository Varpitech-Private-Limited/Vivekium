import type { Metadata } from "next";

import { CtaBand } from "@/components/landing/home-sections";
import { InvestmentSection } from "@/components/landing/investment-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/investment",
  title: "Plans & Pricing",
  description: "Vivekium plans and prices, excluding GST. Every feature on every plan, with no seats and no limits on jobs, recruiters or candidates.",
});

export default function InvestmentPage() {
  return (
    <main id="main">
      <InvestmentSection />
      <CtaBand />
    </main>
  );
}
