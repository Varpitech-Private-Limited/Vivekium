import type { MetadataRoute } from "next";

import { INSIGHTS } from "@/lib/insights";
import { SITE_URL } from "@/lib/site";

/**
 * The sitemap lists ONLY the genuinely public marketing and legal pages.
 * /clients is hidden and redirects to Home, and /investment moved to /pricing
 * (owner brief 2026-12-24), so neither is listed. The Insights list and every
 * article in lib/insights.ts are listed.
 *
 * It deliberately does NOT fetch from the backend and does NOT enumerate
 * employer slugs. That would require a network call at build time against an
 * API that may be down, and would leak the customer list.
 *
 * An employer page is still reachable and still indexable: it is linked from
 * the /employers directory, and robots.txt allows the subtree. What is absent is a machine-readable roster of every company that
 * has signed with ReadyPick, published from our own domain.
 *
 * Individual /apply pages are absent for a related reason: a job lives for
 * exactly thirty days, so a build-time snapshot of them would advertise dead
 * URLs for as long as the deployment stands. Crawlers reach them through the
 * employer pages, which are generated live.
 */

export default function sitemap(): MetadataRoute.Sitemap {
  // One timestamp for the whole build. These pages are edited in the source
  // tree, so the deploy IS their last modification.
  const lastModified = new Date();

  return [
    { url: `${SITE_URL}/`, lastModified, changeFrequency: "monthly", priority: 1 },
    { url: `${SITE_URL}/why`, lastModified, changeFrequency: "monthly", priority: 0.8 },
    { url: `${SITE_URL}/report`, lastModified, changeFrequency: "monthly", priority: 0.8 },
    { url: `${SITE_URL}/humalligence`, lastModified, changeFrequency: "monthly", priority: 0.6 },
    { url: `${SITE_URL}/pricing`, lastModified, changeFrequency: "monthly", priority: 0.8 },
    { url: `${SITE_URL}/company`, lastModified, changeFrequency: "monthly", priority: 0.6 },
    { url: `${SITE_URL}/demo`, lastModified, changeFrequency: "monthly", priority: 0.7 },
    { url: `${SITE_URL}/insights`, lastModified, changeFrequency: "monthly", priority: 0.6 },
    ...INSIGHTS.map((insight) => ({
      url: `${SITE_URL}/insights/${insight.slug}`,
      lastModified: new Date(insight.published),
      changeFrequency: "yearly" as const,
      priority: 0.5,
    })),
    {
      url: `${SITE_URL}/privacy`,
      lastModified,
      changeFrequency: "yearly",
      priority: 0.3,
    },
    {
      url: `${SITE_URL}/terms`,
      lastModified,
      changeFrequency: "yearly",
      priority: 0.3,
    },
  ];
}
