import type { Metadata } from "next";

import { CompanySection } from "@/components/landing/company-section";
import { CtaBand } from "@/components/landing/home-sections";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Varpitech",
  description: "A company that builds products to help businesses see their people as Human Intelligence.",
});

export default function CompanyPage() {
  return (
    <main id="main">
      <CompanySection />
      <CtaBand />
    </main>
  );
}
