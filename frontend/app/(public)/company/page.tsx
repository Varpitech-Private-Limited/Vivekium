import type { Metadata } from "next";

import { CompanySection } from "@/components/landing/company-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Company",
  description: "Built by a leader who has sat in the chair.",
});

export default function CompanyPage() {
  return (
    <main id="main">
      <CompanySection />
    </main>
  );
}
