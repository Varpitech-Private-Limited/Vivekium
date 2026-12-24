import type { Metadata } from "next";

import { CompanyPage } from "@/components/site/v/company";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Varpitech: The Company Behind Vivekium",
  description: "Meet the team behind Vivekium and Humalligence Lab.",
});

export default function Page() {
  return (
    <main id="main">
      <CompanyPage />
    </main>
  );
}
