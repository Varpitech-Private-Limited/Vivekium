import type { Metadata } from "next";

import { ClientsSections } from "@/components/site/hidden/clients-sections";
import { ButtonLink, Container, Section, SectionHeading } from "@/components/site/primitives";
import { publicPageMetadata } from "@/lib/site";

// Hidden since 2026-12-24 (brief): /clients redirects to Home and is off the
// menu, footer and sitemap. The page is kept for later use.
export const metadata: Metadata = publicPageMetadata({
  path: "/clients",
  title: "Clients",
  description:
    "Vivekium is opening conversations with organisations interested in a more considered approach to acquiring Human Intelligence.",
});

export default function ClientsPage() {
  return (
    <main id="main">
      <ClientsSections />
      <Section tone="pale">
        <Container className="flex flex-wrap items-center justify-between gap-6">
          <SectionHeading>Bring one role you are filling now</SectionHeading>
          <ButtonLink href="/demo">Book Demo</ButtonLink>
        </Container>
      </Section>
    </main>
  );
}
