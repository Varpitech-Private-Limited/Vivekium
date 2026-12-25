import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { JsonLd } from "@/components/json-ld";
import { InsightArticlePage } from "@/components/site/v/insights";
import {
  INSIGHT_AUTHOR,
  INSIGHT_PUBLISHER,
  INSIGHTS,
  findInsight,
  insightShareImage,
  type Insight,
} from "@/lib/insights";
import { SITE_URL, publicPageMetadata } from "@/lib/site";

interface Props {
  params: Promise<{ slug: string }>;
}

/** Every article is built ahead; any other address under /insights is a 404. */
export const dynamicParams = false;

export function generateStaticParams() {
  return INSIGHTS.map(({ slug }) => ({ slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const insight = findInsight((await params).slug);
  if (!insight) return {};
  const base = publicPageMetadata({
    path: `/insights/${insight.slug}`,
    title: `${insight.title} | Vivekium`,
    description: insight.summary,
    image: { url: insightShareImage(insight.slug), width: 1200, height: 630, alt: insight.coverAlt },
  });
  return {
    ...base,
    openGraph: { ...base.openGraph, type: "article", publishedTime: insight.published, authors: [INSIGHT_AUTHOR.name] },
  };
}

/** Article structured data: headline, author, publisher, picture and date. No profile link. */
function articleJsonLd(insight: Insight) {
  return {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: insight.title,
    description: insight.summary,
    image: [`${SITE_URL}${insightShareImage(insight.slug)}`],
    datePublished: insight.published,
    dateModified: insight.published,
    author: { "@type": "Person", name: INSIGHT_AUTHOR.name },
    publisher: { "@type": "Organization", name: INSIGHT_PUBLISHER },
    mainEntityOfPage: `${SITE_URL}/insights/${insight.slug}`,
  };
}

export default async function Page({ params }: Props) {
  const insight = findInsight((await params).slug);
  if (!insight) notFound();
  return (
    <main id="main">
      <JsonLd data={articleJsonLd(insight)} />
      <InsightArticlePage insight={insight} />
    </main>
  );
}
