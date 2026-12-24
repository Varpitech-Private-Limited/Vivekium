import type { Metadata } from "next";

import { DemoPage } from "@/components/site/demo/demo-page";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/demo",
  title: "Book a Vivekium Demo",
  description: "Bring one role and see how Vivekium reads it, in 30 minutes.",
});

export default function Page() {
  return (
    <main id="main">
      <DemoPage />
    </main>
  );
}
