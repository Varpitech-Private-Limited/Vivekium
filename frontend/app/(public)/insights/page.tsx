import type { Metadata } from "next";

import { Band, BandHeading } from "@/components/landing/band";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/insights",
  title: "Insights",
  description: "Practical thinking from the Vivekium team on evidence-led candidate decisions, assessment and trust.",
});

const ARTICLES = [
  ["Decision quality", "Why a shortlist needs evidence, not another score", "A score compresses uncertainty. A good candidate analysis names it, connects it to evidence and gives the interviewer a useful next question."],
  ["Candidate trust", "Consent should feel like a choice, not a buried checkbox", "Clear purpose, retention and withdrawal language is part of the product experience. It tells a candidate what happens before they share anything."],
  ["Interviews", "The interview should begin where the report ends", "When known strengths and open questions are already visible, the panel can spend its limited time testing judgement rather than repeating the resume."],
  ["Operating model", "Why one evidence trail beats six disconnected tools", "Context is lost at every hand-off. One continuous trail makes approvals, communication and later review easier to explain."],
] as const;

export default function InsightsPage() {
  return (
    <main id="main">
      <Band tone="canvas" labelledBy="insights-title">
        <BandHeading as="h1" id="insights-title" title="Insights">
          <p>
            Practical notes from the Vivekium team for people leaders who want faster, clearer and more accountable
            decisions about the candidates they appoint.
          </p>
        </BandHeading>
        <ul className="mt-12 border-t border-border">
          {ARTICLES.map(([topic, title, body]) => (
            <li
              key={title}
              className="grid gap-2 border-b border-border py-8 md:grid-cols-[minmax(0,14rem)_minmax(0,1fr)] md:gap-10"
            >
              <p className="font-semibold text-ink">{topic}</p>
              <article>
                <h2 className="font-display text-title text-ink">{title}</h2>
                <p className="mt-3 text-prose-lg text-ink">{body}</p>
              </article>
            </li>
          ))}
        </ul>
      </Band>
    </main>
  );
}
