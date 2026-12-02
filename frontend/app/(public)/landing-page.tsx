import { AudienceSection } from "@/components/landing/audience-section";
import { ClosingBand } from "@/components/landing/closing-band";
import { ContrastSection } from "@/components/landing/contrast-section";
import { HomeHero } from "@/components/landing/home-hero";
import { ProductGallery } from "@/components/landing/product-gallery";
import { ProductShowcase } from "@/components/landing/product-showcase";

import { LandingView } from "./landing-view";
import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/**
 * The public landing page, built from the approved Home copy: the cover with
 * the city drawing, what most tools read against what Vivekium reads, the real
 * product screens, who it is built for, and the closing invitation. Pricing
 * lives on its own page (`/pricing`). No sample report is shown here.
 */
export function LandingPage() {
  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-ink">
      <LandingView />
      <SiteHeader />

      <main id="main" className="flex-1">
        <HomeHero />
        <ProductGallery />
        <ContrastSection />
        <ProductShowcase />
        <AudienceSection />
        <ClosingBand />
      </main>

      <SiteFooter />
    </div>
  );
}
