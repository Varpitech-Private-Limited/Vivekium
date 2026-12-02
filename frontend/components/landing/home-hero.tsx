import Link from "next/link";

import SketchCityHero from "@/components/ui/sketch-city-hero";
import { Button } from "@/components/ui/button";

/**
 * The cover of `/`. Every word is the owner's approved Home copy: change none
 * of it without a new ruling.
 */
export function HomeHero() {
  return (
    <SketchCityHero
      eyebrow="For the leaders who own the hire"
      headline={["Know them before", "you meet them."]}
      tagline="Powered by agentic AI"
      blurb="Acquire human intelligence for your business. Vivekium reads what your business needs, assesses every candidate against it, and puts a report in your hands that you can defend in the room. You define the role. You make the offer. The agents do everything between."
      note="Nothing is assessed until your team has locked the role."
      height="max(100svh, 54rem)"
      actions={
        <Button asChild size="xl">
          <Link href="/demo">Book Demo</Link>
        </Button>
      }
    />
  );
}
