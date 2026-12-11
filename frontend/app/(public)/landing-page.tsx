import { HomeSummary } from "@/components/landing/home-summary";
import { LandingHero } from "@/components/landing/landing-hero";
import { ProductGallery } from "@/components/landing/product-gallery";
import { ProductShowcase } from "@/components/landing/product-showcase";

import { LandingView } from "./landing-view";
import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/**
 * The home page (docs/product/LANDING_PAGE.md section 4): the cover with the
 * city drawing, the rotating screen band, the product walkthrough and a short
 * way into each page. The rest of the rule book lives on /why, /report,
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
        <ProductGallery />
        <ProductShowcase />
        <HomeSummary />
      </main>

      <SiteFooter />
    </div>
  );
}
