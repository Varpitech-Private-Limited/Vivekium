import Link from "next/link";
import type { Metadata } from "next";

import { SiteFooter } from "@/components/site/v/footer";
import { SiteHeader } from "@/components/site/v/header";

import "./(public)/site.css";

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
    <div data-not-found className="site-light flex min-h-screen flex-col overflow-x-clip bg-white text-ink">
      <SiteHeader />
      <main id="main" className="vs flex-1">
        <section className="sec sl">
          <div className="w st">
            <h1>We could not find that page</h1>
            <p className="lead">It may have moved. These links will help.</p>
            <div className="btns">
              <Link className="btn" href="/">
                Home
              </Link>
              <Link className="btn o" href="/company#contact">
                Contact
              </Link>
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
