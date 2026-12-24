import type { Metadata } from "next";

import { CompanyPage as CompanyContent } from "@/components/site/company/company-page";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Varpitech: The Company Behind Vivekium",
  description: "Meet the team behind Vivekium and Humalligence Lab.",
});

export default function CompanyPage() {
  return (
    <main id="main">
      <CompanyContent />
    </main>
  );
}
