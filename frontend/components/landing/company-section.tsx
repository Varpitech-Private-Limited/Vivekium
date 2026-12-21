import { Mail, MapPin } from "lucide-react";

import { COMPANY_ADDRESS, REQUEST_ACCESS_HREF } from "@/lib/site";

import { Band, BandHeading } from "./band";
import { Lineage } from "./visuals";

const BELIEFS = [
  "A role is not a job description. It is what this business, this function and this role need, now and in the next few years.",
  "A CV tells you what a person has done. A V-HINT Analysis tells you how they think, how they work and what they have delivered.",
  "Good judgement needs good evidence that a leader can read and question.",
  "Applied AI informs the decision. People make it.",
  "Candidate data is handled with care, in line with India's Digital Personal Data Protection Act, 2023.",
] as const;

const LEADERS = [
  {
    name: "Manjunath Sastry Madugula",
    role: "Founder and CEO",
    linkedIn: "https://www.linkedin.com/in/manjuchro",
    profile: [
      "Manju has spent more than 25 years in HR and HR technology. He has led HR at CHRO level in organisations of 1,000 to 3,000 people, across life sciences, US healthcare, FMCG, manufacturing, IT and engineering, and HR technology. He has reviewed more than 600 HR products worldwide and advised around 15 companies on HR technology and transformations.",
      "Our founder earlier built Recruitrix.ai, a first-of-its-kind AI-driven integrated platform as a service (iPaaS) for hiring, which was successfully acquired.",
      "Through interactions with 100+ Industry, Business and HR Leaders, he gathered perspectives, thoughts, challenges and expectations that helped inform the conception of Humalligence and the design direction of Vivekium.",
    ],
  },
  {
    name: "Saravan Kumar M K",
    role: "Founding Engineer",
    linkedIn: "https://www.linkedin.com/in/saravankumarmk",
    profile: [
      "Saravan Kumar M K is an AI and software engineer who has worked on multiple AI-driven products, taking ideas from design to working applications. At Varpitech, he builds Vivekium across its AI workflows, backend systems and user-facing platform. He brings experience in agentic AI, LLM applications, backend development, full-stack engineering and cloud deployment, with a focus on turning complex ideas into useful products.",
      "He also runs his own startup, where he builds products for clients.",
    ],
  },
] as const;

/** The official LinkedIn "in" mark; lucide's is an outline, not the brand's. */
function LinkedInGlyph() {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5 fill-current" aria-hidden="true">
      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
    </svg>
  );
}

const TEXT_LINK =
  "rounded-sm font-medium text-ink underline underline-offset-4 hover:decoration-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/** Varpitech (/company): the company, what it builds and how, who leads it, where it is. */
export function CompanySection() {
  return (
    <>
      <Band id="about-varpitech" tone="canvas" labelledBy="company-title">
        <BandHeading as="h1" id="company-title" title="Varpitech Private Limited">
          <p>
            A Hyderabad company that builds products to help businesses see their people as Human Intelligence. Every
            business runs on what its people know, can do and are willing to learn. We use Applied AI to help an
            organisation understand its Human Intelligence, acquire the right Human Intelligence for what the business
            needs next, and use it well.
          </p>
          <p>
            Varpitech is a technology company focused on creating intelligent solutions for complex organisational and
            business challenges. Its focus is on applying emerging technologies, particularly Artificial Intelligence,
            to problems where deeper understanding, contextual intelligence and better decisions can create meaningful
            value.
          </p>
        </BandHeading>
        <p className="mt-8 text-sm text-ink">The company behind Vivekium</p>
      </Band>

      <Band id="about-vivekium" tone="dark" labelledBy="about-vivekium-title">
        <BandHeading id="about-vivekium-title" title="Vivekium">
          <p>
            Vivekium represents a different approach to Human Intelligence Acquisition. Rather than treating people as
            profiles to be searched, ranked or filtered, Vivekium applies AI to develop a broader understanding of
            individuals in the context of organisational needs. Its purpose is to help organisations move beyond
            conventional recruitment technology and make more informed decisions about the Human Intelligence they
            acquire.
          </p>
          <p>
            Its conception and design direction were informed by insights gathered through the founder&apos;s
            interactions with 100+ Industry, Business and HR Leaders. Their perspectives, experiences, challenges and
            expectations helped shape the product&apos;s approach to Human Intelligence.
          </p>
        </BandHeading>
      </Band>

      <Band id="innovation" tone="canvas" labelledBy="innovation-title">
        <BandHeading id="innovation-title" title="Our approach to innovation">
          <p>
            Varpitech&apos;s approach begins with understanding the real challenges faced by people and businesses.
            Through Humalligence, the company listens to industry, business and HR leaders, understands the market and
            available solutions, identifies unmet needs, and designs solutions grounded in those needs.
          </p>
          <p>
            Vivekium is the first major product to emerge from this approach. Varpitech intends to carry the same
            needs-led philosophy into future solutions addressing People and Business challenges.
          </p>
        </BandHeading>
        <div className="mt-12">
          <Lineage current="/company" />
        </div>
        <div className="mt-14 border-t border-ink pt-8">
          <h3 className="font-display text-title text-ink">100+ interactions with Industry, Business and HR Leaders</h3>
          <p className="mt-3 text-prose-lg text-ink">
            Insights gathered through the founder&apos;s interactions with 100+ Industry, Business and HR Leaders helped
            inform the thinking and direction behind Humalligence and Vivekium.
          </p>
        </div>
      </Band>

      <Band id="leadership" tone="surface" labelledBy="leadership-title">
        <BandHeading id="leadership-title" title="Leadership" />
        <div className="mt-12 border-t border-border">
          {LEADERS.map((leader) => (
            <article
              key={leader.name}
              aria-labelledby={`leader-${leader.linkedIn.split("/").pop()}`}
              className="grid gap-6 border-b border-border py-10 min-[1024px]:grid-cols-[minmax(0,20rem)_minmax(0,1fr)] min-[1024px]:gap-16"
            >
              <div>
                <h3 id={`leader-${leader.linkedIn.split("/").pop()}`} className="font-display text-title text-ink">
                  {leader.name}
                </h3>
                <p className="mt-2 font-semibold text-ink">{leader.role}</p>
                <a
                  href={leader.linkedIn}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={`${leader.name} on LinkedIn (opens in a new tab)`}
                  className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg text-ink underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <span className="text-[#0A66C2]">
                    <LinkedInGlyph />
                  </span>
                  LinkedIn
                </a>
              </div>
              <div className="grid gap-4 text-prose-lg text-ink">
                {leader.profile.map((paragraph) => (
                  <p key={paragraph}>{paragraph}</p>
                ))}
              </div>
            </article>
          ))}
        </div>
      </Band>

      <Band id="team" tone="canvas" labelledBy="team-title">
        <BandHeading id="team-title" title="Our team">
          <p>
            Vivekium is developed by an engineering team working across product development and technology under the
            direction of its founding leadership.
          </p>
        </BandHeading>
      </Band>

      <Band id="what-we-believe" tone="dark" labelledBy="what-we-believe-title">
        <BandHeading id="what-we-believe-title" title="What we believe">
          <p>These beliefs shape every decision we make about Vivekium and the people who use it.</p>
        </BandHeading>
        <ul aria-labelledby="what-we-believe-title" className="mt-12 border-t border-border">
          {BELIEFS.map((belief) => (
            <li key={belief} className="border-b border-border py-6 font-display text-title text-ink [text-wrap:pretty]">
              {belief}
            </li>
          ))}
        </ul>
      </Band>

      <Band id="where-to-find-us" tone="surface" labelledBy="where-to-find-us-title">
        <BandHeading id="where-to-find-us-title" title="Where to find us" />
        <address className="mt-8 grid gap-4 text-prose-lg not-italic text-ink">
          <div className="flex gap-3">
            <MapPin className="mt-1 h-5 w-5 shrink-0 text-teal-700" aria-hidden="true" />
            <div>
              <p className="font-semibold">Varpitech Private Limited</p>
              <p>{COMPANY_ADDRESS}</p>
            </div>
          </div>
          <p className="flex items-center gap-3">
            <Mail className="h-5 w-5 shrink-0 text-teal-700" aria-hidden="true" />
            <a href={REQUEST_ACCESS_HREF} className={TEXT_LINK}>
              contact@vivekium.com
            </a>
          </p>
        </address>
      </Band>
    </>
  );
}
