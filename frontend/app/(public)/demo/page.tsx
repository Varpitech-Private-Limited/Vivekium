import type { Metadata } from "next";

import { DemoSection, LoginSection } from "@/components/landing/demo-section";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/demo",
  title: "Book Demo",
  description: "Book a product demo with the Vivekium team.",
});

export default function DemoPage() {
  return (
    <main id="main">
      <DemoSection />
      <LoginSection />
    </main>
  );
}
