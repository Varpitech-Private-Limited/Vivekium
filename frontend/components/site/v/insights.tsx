/* eslint-disable @next/next/no-img-element */
// The Insights list and article pages (owner, 2026-12-26), in the site's own
// classes. Every word comes from lib/insights.ts.

import { Fragment, type ReactNode } from "react";
import Link from "next/link";

import {
  INSIGHT_AUTHOR,
  INSIGHTS,
  insightCover,
  insightDate,
  readNext,
  type Insight,
  type InsightBlock,
} from "@/lib/insights";

function Cover({ insight, eager = false, sizes }: { insight: Insight; eager?: boolean; sizes: string }) {
  return (
    <img
      className="ins-img"
      alt={insight.coverAlt}
      src={insightCover(insight.slug)}
      width={1600}
      height={840}
      sizes={sizes}
      loading={eager ? undefined : "lazy"}
      fetchPriority={eager ? "high" : undefined}
      decoding="async"
    />
  );
}

const href = (insight: Insight) => `/insights/${insight.slug}`;

/** A card whose title is its one link; the link's hit area covers the whole card. */
function Card({ insight, featured = false }: { insight: Insight; featured?: boolean }) {
  const Title = featured ? "h2" : "h3";
  return (
    <article className={featured ? "card ins-card ins-feature" : "card ins-card"}>
      <Cover insight={insight} eager={featured} sizes="(max-width: 860px) 100vw, 560px" />
      <div className="ins-text">
        <p className="ins-topic">{insight.topic}</p>
        <Title>
          <Link href={href(insight)} className="ins-link">
            {insight.title}
          </Link>
        </Title>
        <p>{insight.summary}</p>
        <p className="note">{insight.minutes} min read</p>
        <span className={featured ? "btn o ins-cta" : "ins-more"} aria-hidden="true">
          Read the article
        </span>
      </div>
    </article>
  );
}

export function InsightsListPage() {
  const [first, ...rest] = INSIGHTS;
  return (
    <div className="vs page" id="p-insights">
      <section className="sec sl ins-hero">
        <div className="w st">
          <h1>Insights</h1>
          <p className="lead">Clear thinking on people, business and Applied AI, from Humalligence Lab.</p>
        </div>
      </section>
      <section className="sec">
        <div className="w st" style={{ gap: "28px" }}>
          <Card insight={first} featured />
          <div className="g2 ins-grid">
            {rest.map((insight) => (
              <Card key={insight.slug} insight={insight} />
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}

/** A paragraph's "[n]" becomes a small link to source n. */
function withCitations(text: string): ReactNode {
  return text.split(/\s?\[(\d+)\]/).map((part, i) =>
    i % 2 === 0 ? (
      <Fragment key={i}>{part}</Fragment>
    ) : (
      <sup key={i} className="ins-cite">
        <a href={`#source-${part}`} aria-label={`Source ${part}`}>
          [{part}]
        </a>
      </sup>
    ),
  );
}

function Block({ block }: { block: InsightBlock }) {
  switch (block.type) {
    case "p":
      return <p>{withCitations(block.text)}</p>;
    case "h2":
      return <h2>{block.text}</h2>;
    case "ul":
      return (
        <ul>
          {block.items.map((item) => (
            <li key={item.text}>
              {item.lead ? <b>{item.lead} </b> : null}
              {withCitations(item.text)}
            </li>
          ))}
        </ul>
      );
    case "table":
      return (
        <div className="tb" tabIndex={0} role="region" aria-label={block.head.filter(Boolean).join(", ")}>
          <table>
            <thead>
              <tr>
                {block.head.map((cell) => (
                  <th key={cell} scope="col">
                    {cell}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row) => (
                <tr key={row[0]}>
                  {row.map((cell, i) => (
                    <td key={i}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
  }
}

export function InsightArticlePage({ insight }: { insight: Insight }) {
  return (
    <div className="vs page" id="p-insight">
      <article>
        <section className="sec ins-head">
          <div className="w">
            <div className="ins-col st">
              <p className="ins-topic">{insight.topic}</p>
              <h1>{insight.title}</h1>
              <p className="lead">{insight.dek}</p>
              <p className="note">
                <b>{INSIGHT_AUTHOR.name}</b>, {INSIGHT_AUTHOR.role}.{" "}
                <time dateTime={insight.published}>{insightDate(insight.published)}</time>. {insight.minutes} min read
              </p>
              <Cover insight={insight} eager sizes="(max-width: 860px) 100vw, 772px" />
            </div>
          </div>
        </section>
        <section className="sec ins-body">
          <div className="w">
            <div className="ins-col ins-prose">
              {insight.body.map((block, i) => (
                <Block key={i} block={block} />
              ))}

              <aside className="ins-author" aria-labelledby="about-the-author">
                <h2 id="about-the-author">About the author</h2>
                <p>{INSIGHT_AUTHOR.about}</p>
              </aside>

              <div className="ins-sources">
                <h2 id="sources">Sources</h2>
                <ol aria-labelledby="sources">
                  {insight.sources.map((source, i) => (
                    <li key={source.url} id={`source-${i + 1}`}>
                      <a href={source.url} target="_blank" rel="noopener noreferrer">
                        {source.text}
                        <span className="sr-only"> (opens in a new tab)</span>
                      </a>
                    </li>
                  ))}
                </ol>
              </div>

              <div className="btns">
                <Link className="btn" href="/report">
                  See a sample V-HINT Analysis
                </Link>
                <Link className="btn o" href="/demo">
                  Book Demo
                </Link>
              </div>
            </div>
          </div>
        </section>
      </article>
      <section className="sec ins-next" aria-labelledby="read-next">
        <div className="w">
          <div className="ins-col st" style={{ gap: "22px" }}>
            <h2 id="read-next">Read next</h2>
            <div className="g2">
              {readNext(insight.slug).map((next) => (
                <article key={next.slug} className="card ins-card ins-mini">
                  <Cover insight={next} sizes="(max-width: 860px) 100vw, 380px" />
                  <h3>
                    <Link href={href(next)} className="ins-link">
                      {next.title}
                    </Link>
                  </h3>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
