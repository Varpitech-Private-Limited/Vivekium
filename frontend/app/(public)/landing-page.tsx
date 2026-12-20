import { CtaBand, JourneySection, ProblemSection, ReportTeaser } from "@/components/landing/home-sections";
import { LandingHero } from "@/components/landing/landing-hero";

import { LandingView } from "./landing-view";
import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/**
 * The home page (docs/product/LANDING_PAGE.md section 4): the promise and the
 * product, the problem Vivekium solves, how a role moves through it, what the
 * V-HINT Analysis holds, and the way to a demo. Detail lives on /why, /report,
 * /company, /investment and /demo.
 */
export function LandingPage() {
  return (
    <div className="flex min-h-dvh flex-col overflow-x-clip bg-canvas text-ink">
      <LandingView />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[60] focus:bg-brand-600 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
      >
        Skip to content
      </a>
      <SiteHeader />

      <main id="main" className="flex-1">
        <LandingHero />
        <ProblemSection />
        <JourneySection />
        <ReportTeaser />
        <CtaBand />
      </main>

      <SiteFooter />
    </div>
  );
}
