import type { Metadata } from "next";

import { publicPageMetadata } from "@/lib/site";

import { PricingCatalogue } from "./pricing-catalogue";

// The public pricing page is also linked from the header and footer. The same
// catalogue appears inside the landing page's Start section beside Open a role.
//
// Every figure on it is the server's published C-11 plan list
// (`GET /billing/public/plans`), rendered by the client component the
// same way the public employer pages read their data. There is no price in
// this tree and no cached fallback: if the catalogue cannot be read, the page
// says so rather than showing a figure checkout might not charge.

export const metadata: Metadata = publicPageMetadata({
  path: "/pricing",
  title: "Pricing",
  description:
    "Vivekium plans: a fixed number of reports, unused reports roll over for three months, and every feature on every plan.",
});

export default function PricingPage() {
  return (
    <main id="main" className="mx-auto max-w-7xl px-6 py-16">
      <div className="mb-12 text-center">
        <h1 className="type-display mx-auto">Plans</h1>
        <p className="type-lead mx-auto mt-4 text-muted-foreground">You buy a fixed number of reports. Every plan includes the complete platform. All prices exclude GST.</p>
      </div>
      <PricingCatalogue />
    </main>
  );
}
