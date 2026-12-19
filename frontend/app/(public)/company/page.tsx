import type { Metadata } from "next";

import { CompanySection } from "@/components/landing/company-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Company",
  description: "Build Human Intelligence. The company, the beliefs and the people behind Vivekium.",
});

export default function CompanyPage() {
  return (
    <main id="main">
      <CompanySection />
    </main>
  );
}
