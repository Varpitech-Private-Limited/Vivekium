import type { Metadata } from "next";

import { WhyPage } from "@/components/site/v/why";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/why",
  title: "Why and How Vivekium Works",
  description: "How Vivekium goes from your business need to a confident decision, in five steps.",
});

export default function Page() {
  return (
    <main id="main">
      <WhyPage />
    </main>
  );
}
