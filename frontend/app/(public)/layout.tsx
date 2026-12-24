import { RevealWithoutScript } from "@/components/site/hidden/band";
import { SiteJsonLd } from "@/components/site-json-ld";

import { SiteFooter } from "@/components/site/v/footer";
import { SiteHeader } from "@/components/site/v/header";

import "./site.css";

/**
 * The frame for every public page. `/` sits at the app root and wraps its
 * content in this same frame (see `landing-page.tsx`). The header is sticky,
 * so it takes its own room and the page needs no top offset.
 */
export default function PublicLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <div className="site-light flex min-h-screen flex-col overflow-x-clip bg-white text-ink">
      <SiteJsonLd />
      <RevealWithoutScript />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[60] focus:rounded-xl focus:bg-violet-600 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
      >
        Skip to content
      </a>
      <SiteHeader />
      <div className="flex-1">{children}</div>
      <SiteFooter />
    </div>
  );
}
