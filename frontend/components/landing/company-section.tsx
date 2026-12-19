import { Mail, MapPin } from "lucide-react";

import { REQUEST_ACCESS_HREF } from "@/lib/site";

import { Band, BandHeading } from "./band";
import { ParameterCards, TrustAndCandidates, VivekiumSteps } from "./company-vivekium";

/** The owner's locked copy, word for word (LANDING_PAGE.md section 5). */
const BELIEFS = [
  "A role is not a job description. It is what this business, this function and this role need, now and in the next few years.",
  "A CV tells you what a person has done. A good conversation tells you how they think and what they have delivered.",
  "Good judgement needs good evidence, in words a leader can read and question.",
  "Candidates deserve respect. They know what the conversation is for and agree before it begins.",
  "Their data is handled with care, in line with India's Digital Personal Data Protection Act, 2023.",
] as const;

const LEADERS = [
  {
    initials: "MM",
    name: "Manjunath Sastry Madugula",
    role: "Founder and CEO",
    linkedIn: "https://www.linkedin.com/in/manjuchro",
    profile: [
      "Manju has spent more than 25 years in HR and HR technology. He has led HR at CHRO level in organisations of 1,000 to 3,000 people, across life sciences, healthcare, FMCG, IT and engineering, and HR technology. He has reviewed more than 600 HR products worldwide and advised around 15 companies on HR technology.",
      "Before designing Vivekium, he spent two years speaking with more than 100 HR leaders. They kept saying the same thing: appointments go wrong when the business need is not clear at the start.",
    ],
  },
  {
    initials: "SK",
    name: "Saravan Kumar M K",
    role: "Founding Engineer",
    linkedIn: "https://www.linkedin.com/in/saravankumarmk",
    profile: [
      "Saravan Kumar M K is an AI and software engineer who has worked on multiple AI-driven products, taking ideas from design to working applications. At Varpitech, he builds Vivekium across its AI workflows, backend systems and user-facing platform. His work includes engineering the systems behind role-specific candidate conversations, AI-led analysis and report generation, as well as the infrastructure that supports the product. He brings experience in agentic AI, LLM applications, backend development, full-stack engineering and cloud deployment, with a focus on turning complex ideas into useful products.",
    ],
  },
] as const;

/** The official LinkedIn "in" mark; lucide's is an outline, not the brand's. */
function LinkedInGlyph() {
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6 fill-current" aria-hidden="true">
      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
    </svg>
  );
}

/** Company (/company): the six sections of the owner's page, in order. */
export function CompanySection() {
  return (
    <>
      <h1 className="sr-only">Company</h1>

      <Band id="about-varpitech" tone="canvas" labelledBy="about-varpitech-title">
        <div className="grid gap-8 min-[920px]:grid-cols-[.8fr_1.2fr] min-[920px]:gap-16">
          <div>
            <h2 id="about-varpitech-title" className="font-sans type-eyebrow text-teal-700">About Varpitech</h2>
            <p className="mt-3 type-section-title text-ink">Build Human Intelligence.</p>
          </div>
          <div className="grid gap-6 type-prose-lg text-ink">
            <p>
              Varpitech Private Limited is a Hyderabad company that builds products to help businesses see their people as Human Intelligence. Every business runs on what its people know, can do and are willing to learn. We use applied AI to help an organisation understand its Human Intelligence, acquire the right Human Intelligence for what the business needs next, and use it well.
            </p>
            <p className="rounded-xl border border-teal-600 bg-surface p-6">
              Through our <strong className="font-semibold">Humalligence Research Lab</strong>, we are working to bring Human Intelligence products at the strategic level to CXOs and the Board, using applied AI.
            </p>
            <p>
              We are also working on more products for the problems industries face today. They come from our conversations with business leaders, HR leaders and management.
            </p>
            <p>
              Our founder earlier built Recruitrix.ai, a first-of-its-kind AI-driven integrated platform as a service (iPaaS) for hiring, which was successfully acquired.
            </p>
          </div>
        </div>
      </Band>

      <VivekiumSteps />
      <ParameterCards />
      <TrustAndCandidates />

      <Band id="what-we-believe" tone="dark" labelledBy="what-we-believe-title">
        <BandHeading id="what-we-believe-title" title="What we believe" lead="Five beliefs that shape how Vivekium works." />
        <ul className="mt-10 divide-y divide-border border-y border-border">
          {BELIEFS.map((belief) => (
            <li key={belief} className="py-5">
              <p className="type-prose-lg text-ink">{belief}</p>
            </li>
          ))}
        </ul>
      </Band>

      <Band id="leadership" tone="surface" labelledBy="leadership-title">
        <BandHeading id="leadership-title" title="Leadership" lead="The people who lead Varpitech and build Vivekium." />
        <div className="mt-10 grid gap-5 min-[920px]:grid-cols-2">
          {LEADERS.map((leader) => (
            <article key={leader.name} className="rounded-xl border border-border bg-canvas p-6 sm:p-8">
              <div className="flex items-center gap-4">
                <span
                  aria-hidden="true"
                  className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-navy-600 text-subheading text-canvas"
                >
                  {leader.initials}
                </span>
                <div className="min-w-0 flex-1">
                  <h3 className="text-subheading text-ink">{leader.name}</h3>
                  <p className="mt-1 type-eyebrow text-teal-700">{leader.role}</p>
                </div>
                <a
                  href={leader.linkedIn}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={`${leader.name} on LinkedIn (opens in a new tab)`}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-lg text-[#0A66C2] hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <LinkedInGlyph />
                </a>
              </div>
              <div className="mt-6 grid gap-4 type-prose text-ink">
                {leader.profile.map((paragraph) => (
                  <p key={paragraph}>{paragraph}</p>
                ))}
              </div>
            </article>
          ))}
        </div>
      </Band>

      <Band id="team" tone="canvas" labelledBy="team-title">
        <BandHeading
          id="team-title"
          title="Team"
          lead="Vivekium is built and run by a team of young engineering graduates who work closely with the founder. They design the conversations, build the product, test every release and support customers directly."
        />
      </Band>

      <Band id="where-to-find-us" tone="surface" labelledBy="where-to-find-us-title">
        <BandHeading id="where-to-find-us-title" title="Where to find us" lead="Our office and our email address." />
        <address className="mt-8 grid gap-4 type-prose-lg not-italic text-ink">
          <div className="flex gap-3">
            <MapPin className="mt-1 h-5 w-5 shrink-0 text-teal-600" aria-hidden="true" />
            <div>
              <p className="font-semibold">Varpitech Private Limited</p>
              <p>WeWork, Raheja Mindspace, Hitec City, Hyderabad</p>
            </div>
          </div>
          <p className="flex items-center gap-3">
            <Mail className="h-5 w-5 shrink-0 text-teal-600" aria-hidden="true" />
            <a
              href={REQUEST_ACCESS_HREF}
              className="rounded-sm font-medium underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              contact@vivekium.com
            </a>
          </p>
        </address>
      </Band>
    </>
  );
}
