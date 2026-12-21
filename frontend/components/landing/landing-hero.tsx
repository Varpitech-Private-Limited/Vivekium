import Link from "next/link";

import { Button } from "@/components/ui/button";

import { HeroArt } from "./visuals";

/** The cover of `/`: the promise and two actions on the left, the artwork on the right. Nothing moves. */
export function LandingHero() {
  return (
    <section aria-labelledby="hero-title" className="px-4 pb-14 pt-24 sm:px-6 md:pb-20 lg:pt-28">
      <div className="mx-auto grid max-w-[1180px] gap-10 min-[1024px]:grid-cols-2 min-[1024px]:items-center min-[1024px]:gap-12">
        <div>
          <h1 id="hero-title" className="type-display text-ink">
            Acquire Human Intelligence, autonomously
          </h1>
          <p className="mt-6 text-lead-sm font-medium text-ink sm:text-lead [text-wrap:pretty]">
            Not another AI-powered hiring tool. A new approach to understanding and acquiring Human Intelligence for
            organisations.
          </p>
          <p className="mt-4 text-prose-lg text-ink [text-wrap:pretty]">
            Vivekium applies AI to bring together the intelligence organisations need to make informed decisions about
            people, going beyond profiles, keywords and conventional recruitment assessments.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="xl">
              <Link href="/demo">Book a demo</Link>
            </Button>
            <Button asChild size="xl" variant="outline">
              <Link href="/report">Explore V-HINT Analysis</Link>
            </Button>
          </div>
          <div className="mt-8 grid gap-1 text-sm text-ink">
            <p>Human Intelligence Acquisition · Applied AI</p>
            <p>Powered by Applied AI · Built for organisations</p>
          </div>
        </div>
        <HeroArt className="mx-auto max-w-[36rem] min-[1024px]:-mr-8 min-[1024px]:w-[calc(100%+2rem)] min-[1024px]:max-w-none" />
      </div>
    </section>
  );
}
