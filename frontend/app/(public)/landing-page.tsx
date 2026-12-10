import { AgentsSection } from "@/components/landing/agent-chain";
import { AnalysisSection } from "@/components/landing/analysis-section";
import { CompanySection } from "@/components/landing/company-section";
import { ContrastSection } from "@/components/landing/contrast-section";
import { DemoSection, LoginSection } from "@/components/landing/demo-section";
import { InvestmentSection } from "@/components/landing/investment-section";
import { LandingHero } from "@/components/landing/landing-hero";
import { OutcomesSection, ParametersSection } from "@/components/landing/parameters-section";
import { TrustSection } from "@/components/landing/trust-section";

import { LandingView } from "./landing-view";
import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/**
 * The public landing page, one page to the rule book in
 * docs/product/LANDING_PAGE.md (L-01): the sections in its order and colour
 * bands, anchors #why, #report, #company, #investment, #demo and #login.
 * Nothing moves on load (V-37); every grade is a word.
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
        <ContrastSection />
        <ParametersSection />
        <OutcomesSection />
        <AnalysisSection />
        <AgentsSection />
        <TrustSection />
        <CompanySection />
        <InvestmentSection />
        <DemoSection />
        <LoginSection />
      </main>

      <SiteFooter />
    </div>
  );
}
