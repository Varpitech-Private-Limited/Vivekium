import type { Metadata } from "next";

import { LabPage } from "@/components/site/lab/lab-page";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/humalligence",
  title: "Humalligence Lab by Varpitech",
  description: "Where every Varpitech product begins, with real challenges from industry, business and HR leaders.",
});

export default function HumalligencePage() {
  return (
    <main id="main">
      <LabPage />
    </main>
  );
}
