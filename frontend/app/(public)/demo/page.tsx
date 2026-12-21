import type { Metadata } from "next";

import { DemoSection } from "@/components/landing/demo-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/demo",
  title: "Book Demo",
  description: "Request a personalised demonstration and explore V-HINT Analysis in the context of your organisation's requirements.",
});

export default function DemoPage() {
  return (
    <main id="main">
      <DemoSection />
    </main>
  );
}
