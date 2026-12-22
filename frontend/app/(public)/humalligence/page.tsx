import type { Metadata } from "next";
import Link from "next/link";

import { CtaBand } from "@/components/landing/home-sections";
import { HumalligenceSections } from "@/components/landing/humalligence-sections";
import { Button } from "@/components/ui/button";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/humalligence",
  title: "Humalligence",
  description:
    "A People & Business Solutions Lab grounded in industry understanding, real-world challenges and solutions designed through Applied AI.",
});

export default function HumalligencePage() {
  return (
    <main id="main">
      <HumalligenceSections />
      <CtaBand>
        <Button asChild size="lg" variant="outline" className="px-6 text-base">
          <Link href="/why">Explore Vivekium</Link>
        </Button>
      </CtaBand>
    </main>
  );
}
