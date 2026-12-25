import type { Metadata } from "next";

/**
 * The canonical origin, defined once for the whole frontend.
 *
 * The business site is vivekium.com (register I-35, I-46) and holds the
 * sign-in page; the product and its API are app.vivekium.com. Older product
 * domains have appeared in this tree before, which is why these are constants
 * rather than strings typed out at each call site. `app/robots.ts`,
 * `app/sitemap.ts`, the root layout's `metadataBase` and the site-level
 * structured data all read SITE_URL, so a host change is one edit.
 */
export const SITE_URL = "https://vivekium.com";

/** The product host: every workspace, the API and the session cookies. */
export const APP_URL = "https://app.vivekium.com";

/**
 * Where the product lives, seen from the page running now (V-51): APP_URL on
 * the business site, whose own host holds no session, and "" (this origin)
 * everywhere else, including the product host and a laptop.
 */
export function productOrigin(): string {
  if (typeof window === "undefined") return "";
  return window.location.origin === SITE_URL ? APP_URL : "";
}

/** The product name, as it appears in a title, a share card and a schema. */
export const SITE_NAME = "Vivekium";

/** The tagline, written one way everywhere (owner brief 2026-12-24). */
export const TAGLINE = "Acquire Human Intelligence. Autonomously.";

/**
 * The home page's description (owner brief 2026-12-24, table "Search files"),
 * also the site-wide meta description, the default share text and the
 * Organization's `description` in structured data. It is the default for every
 * product page that declares none, so it never names PPI (naming rule
 * 2026-08-23).
 */
export const SITE_DESCRIPTION =
  "Know each candidate before you meet them. One written analysis, read against what your business needs.";

/**
 * How a company gets a ReadyPick workspace: it asks for one.
 *
 * There is no employer self sign-up. A customer IS a tenant, and a tenant is
 * created when ReadyPick's own team records a signed agreement (the Business
 * Development portal), after which the customer's first user is invited.
 * `/register` creates a CANDIDATE account (or binds an already invited staff
 * email), so a public "Get started" pointing there turned an employer into a
 * candidate. Every employer call to action on the public site points here
 * instead: the mailbox the site already publishes as its contact, with a
 * subject line that says what the message is.
 */
export const REQUEST_ACCESS_HREF =
  "mailto:contact@vivekium.com?subject=Vivekium%20access%20request";

/**
 * The home page's title (owner brief 2026-12-24), which is also the site-wide
 * default title and the default share title. One constant, read by
 * `app/layout.tsx` and `app/page.tsx`, so the tab, the search result and the
 * share card cannot name the product three ways.
 */
export const LANDING_TITLE = `${SITE_NAME}: ${TAGLINE}`;

/**
 * The link preview, `public/brand/share-image.png` (1200x630), named
 * explicitly. Any page that sets its own `openGraph` REPLACES the inherited
 * object, and the file-convention image (`app/opengraph-image.png`, the same
 * picture) goes with it, so every page that restates Open Graph restates this.
 */
export const SHARE_CARD = {
  url: "/brand/share-image.png",
  width: 1200,
  height: 630,
  alt: LANDING_TITLE,
};

/**
 * Metadata for one public page.
 *
 * WHAT THIS FIXES. Every public page declared its own title, description and
 * canonical and inherited the ROOT layout's Open Graph object unchanged, so
 * measured on the live site, /about, /docs, /insights, /privacy, /terms and
 * /employers all served:
 *
 *     og:url          (the home page URL)
 *     og:title        ReadyPick, know every candidate before you meet them
 *     og:description  Rank every applicant against the role, ...
 *
 * A share of the privacy notice therefore advertised the home page, and every
 * network that treats og:url as the canonical for a share consolidated all six
 * pages onto one URL. The page title and the card title described different
 * pages.
 *
 * Open Graph is NOT deep-merged by Next: a page that sets `openGraph` replaces
 * the parent object rather than extending it, so `type` and `siteName` are
 * restated here and `twitter.card` with them.
 *
 * `images` IS RESTATED TOO, AND THAT WAS FOUND BY BUILDING RATHER THAN BY
 * READING. `app/opengraph-image.png` supplies the card through the file
 * convention, and while a page inherited the root layout's Open Graph object
 * the generated card was merged in for free. The first build of this helper
 * served /about, /docs and /privacy with og:url finally correct and og:image
 * GONE, because the replacement took the merged-in image with it. A card with
 * no image is a worse share than a card pointing at the wrong URL, so the
 * image is named here rather than relied on.
 *
 * THE TITLE IS THE WHOLE TITLE. The brief's table gives each page its full
 * title ("Why and How Vivekium Works"), so it is set `absolute` and the root
 * layout's "| Vivekium" template does not double the name.
 *
 * `path` is relative and is resolved against `metadataBase`, so a page states
 * its path and never its host.
 */
export function publicPageMetadata({
  path,
  title,
  description,
  image = SHARE_CARD,
}: {
  /** Absolute path on this site, leading slash, no host and no trailing slash. */
  path: string;
  /** The whole tab and share title, as the brief's "Search files" table gives it. */
  title: string;
  description: string;
  /** The link preview, when the page has its own (an Insights cover). */
  image?: typeof SHARE_CARD;
}): Metadata {
  const card = image;
  return {
    title: { absolute: title },
    description,
    alternates: { canonical: path },
    openGraph: {
      type: "website",
      siteName: SITE_NAME,
      url: path,
      title,
      description,
      images: [card],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [card],
    },
  };
}

/** Varpitech's office, as the Company page and the footer print it. */
export const COMPANY_ADDRESS = "Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad";
