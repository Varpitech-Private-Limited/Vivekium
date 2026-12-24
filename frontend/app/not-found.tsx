import type { Metadata } from "next";

import { ButtonLink, Buttons, Container, Lead, PageHeadline, Section } from "@/components/site/primitives";

import { SiteFooter } from "./(public)/site-footer";
import { SiteHeader } from "./(public)/site-header";

/**
 * The 404, for every unknown address on every host (owner brief 2026-12-24:
 * an unknown address used to open Login). `proxy.ts` rewrites an address that
 * is neither public nor a signed-in area here with status 404.
 *
 * It wears the public site's frame because a mistyped address is almost
 * always a visitor's, and its two doors, Home and Contact, are right for
 * everybody whatever their role.
 */
export const metadata: Metadata = {
  title: "Page not found",
  // A 404 carries no content worth indexing and an indexed one competes with
  // the real pages.
  robots: { index: false, follow: false },
};

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col overflow-x-clip bg-canvas text-ink">
      <SiteHeader />
      <main id="main" className="flex-1 pt-16">
        <Section tone="slant">
          <Container className="max-w-3xl text-center">
            <PageHeadline>We could not find that page</PageHeadline>
            <Lead className="mt-5">It may have moved. These links will help.</Lead>
            <Buttons className="mt-8 justify-center">
              <ButtonLink href="/">Home</ButtonLink>
              <ButtonLink href="/company#contact" variant="outline">
                Contact
              </ButtonLink>
            </Buttons>
          </Container>
        </Section>
      </main>
      <SiteFooter />
    </div>
  );
}
