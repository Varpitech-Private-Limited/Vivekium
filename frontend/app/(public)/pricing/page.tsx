import type { Metadata } from "next";

import { PricingPage } from "@/components/site/v/pricing";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/pricing",
  title: "Vivekium Plans and Pricing",
  description: "Plans from 20 to 550 reports. Every feature in every plan.",
});

export default function Page() {
  return (
    <main id="main">
      <PricingPage />
    </main>
  );
}
