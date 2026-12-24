import type { Metadata } from "next";

import { Band, BandHeading } from "@/components/site/hidden/band";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/insights",
  title: "Insights",
  description:
    "Perspectives on Applied AI, organisational capability and the changing role of Human Intelligence in business.",
});

const TOPICS = [
  [
    "Decision Quality: Why Human Intelligence cannot be reduced to a score",
    "Explore why meaningful decisions require context, evidence and judgement, not a single number.",
  ],
  [
    "Candidate Trust: Responsible AI and transparency",
    "Consider the role of transparency, appropriate data use and human accountability in AI-supported people decisions.",
  ],
  [
    "Interviews: Intelligence should inform, not replace, conversation",
    "Explore how structured insight can help interviews become more focused and meaningful.",
  ],
  [
    "Operating Model: Human Intelligence as an organisational consideration",
    "Look beyond recruitment operations to the broader role of people and capability in organisational outcomes.",
  ],
] as const;

export default function InsightsPage() {
  return (
    <main id="main">
      <Band tone="canvas" labelledBy="insights-title">
        <BandHeading
          as="h1"
          id="insights-title"
          title="Thinking beyond conventional approaches to Human Intelligence"
        >
          <p>
            Perspectives on Applied AI, organisational capability and the changing role of Human Intelligence in
            business.
          </p>
        </BandHeading>
        <ul className="mt-12 border-t border-border">
          {TOPICS.map(([title, body]) => (
            <li
              key={title}
              className="grid gap-3 border-b border-border py-8 md:grid-cols-2 md:gap-16"
            >
              <h2 className="font-display text-title text-ink">{title}</h2>
              <p className="text-prose-lg text-ink">{body}</p>
            </li>
          ))}
        </ul>
      </Band>
    </main>
  );
}
