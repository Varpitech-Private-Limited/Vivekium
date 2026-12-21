import type { Metadata } from "next";

import { CompanySection } from "@/components/landing/company-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Company",
  description: "Varpitech Private Limited, the company behind Vivekium: what we believe, who leads us and where to find us.",
});

export default function CompanyPage() {
  return (
    <main id="main">
      <CompanySection />
    </main>
  );
}
