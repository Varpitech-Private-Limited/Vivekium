import type { Metadata } from "next";

import { Button } from "@/components/ui/button";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/company",
  title: "Company",
  description: "Built by a leader who has sat in the chair. The previous company was successfully exited. Vivekium is the rebuild.",
});

const PEOPLE = [
  {
    initials: "MM",
    name: "Manjunath Sastry Madugula",
    role: "Founder",
    bio: "More than 25 years in HR leadership in organisations of 1,000 to 3,000 people across life sciences and pharma, healthcare technology and KPO, FMCG, HR technology and AI SaaS, IT and engineering, and HR advisory. He has evaluated more than 600 HR technology platforms and founded and exited an AI hiring platform. Two years of research and conversations with 100+ HR leaders pointed to one problem the market kept missing: hiring for what the business needs, not only what the job description says.",
    links: [{ label: "LinkedIn", href: "https://www.linkedin.com/in/manjuhchro/" }],
  },
  {
    initials: "SK",
    name: "Saravan Kumar M K",
    role: "Founding Engineer",
    bio: "Saravan builds Vivekium end to end: the web workspaces, the APIs and the AI agent workflows. He holds a B.Tech in Electronics and Communication Engineering from SASTRA Deemed University and has three papers accepted at IEEE conferences. He works across AI engineering, agentic workflows and full-stack development.",
    links: [
      { label: "LinkedIn", href: "https://www.linkedin.com/in/saravan-kumar-m-k-35014a220/" },
      { label: "GitHub", href: "https://github.com/Saravankumar25" },
      { label: "Portfolio", href: "https://saravankumar25.github.io/" },
    ],
  },
] as const;

export default function CompanyPage() {
  return (
    <main id="main">
      <section className="border-b border-border">
        <div className="mx-auto max-w-6xl px-6 py-16 lg:px-10">
          <div className="max-w-3xl">
            <p className="type-eyebrow text-teal-700">Company</p>
            <h1 className="mt-4 type-display">Built by a leader who has sat in the chair.</h1>
            <p className="mt-6 type-lead">
              Vivekium exists because the same pattern kept appearing across industries: tools that ranked people, and teams that still could not defend the shortlist.
            </p>
            <p className="mt-4 type-lead">The previous company was successfully exited. Vivekium is the rebuild.</p>
          </div>

          <div className="mt-12 grid gap-6 min-[900px]:grid-cols-2">
            {PEOPLE.map((person, i) => (
              <div key={person.name} className="h-full">
                <article className="flex h-full flex-col rounded-2xl border border-border bg-surface p-6 shadow-card">
                  <div className="flex items-center gap-4">
                    <svg
                      aria-hidden="true"
                      viewBox="0 0 64 64"
                      className="h-16 w-16 shrink-0 text-navy-900"
                    >
                      <rect width="64" height="64" rx="14" fill="currentColor" />
                      <text
                        x="32"
                        y="33"
                        textAnchor="middle"
                        dominantBaseline="central"
                        fontSize="24"
                        fontWeight="600"
                        fill="#ffffff"
                      >
                        {person.initials}
                      </text>
                    </svg>
                    <div>
                      <h2 className="text-xl font-semibold text-heading">{person.name}</h2>
                      <p className="mt-1 type-eyebrow text-teal-700">{person.role}</p>
                    </div>
                  </div>
                  <p className="mt-5 type-prose-lg">{person.bio}</p>
                  <div className="mt-6 flex flex-wrap gap-3">
                    {person.links.map((link) => (
                      <Button key={link.label} asChild variant="outline" size="sm">
                        <a href={link.href} target="_blank" rel="noopener noreferrer">
                          {link.label}
                        </a>
                      </Button>
                    ))}
                  </div>
                </article>
              </div>
            ))}
          </div>

          <div className="mt-6 grid gap-6 min-[900px]:grid-cols-2">
            <div className="h-full">
              <article className="h-full rounded-2xl border border-border bg-muted p-6">
                <h2 className="text-xl font-semibold text-heading">The technical team</h2>
                <p className="mt-4 type-prose-lg">
                  A young, energetic and dynamic team of engineering graduates built Vivekium to world-class standards on the latest technologies available. Their work lets us offer the product at a highly competitive cost.
                </p>
              </article>
            </div>
            <div className="h-full">
              <article className="h-full rounded-2xl bg-navy-900 p-6 text-white">
                <h2 className="text-xl font-semibold text-white">Company details</h2>
                <p className="mt-4 font-medium text-white">Varpitech Private Limited</p>
                <p className="mt-2 text-white">
                  WeWork, Tower #9, Floor #13, Raheja Mindspace, Hitec City, Hyderabad, 500081
                </p>
                <p className="mt-4">
                  <a href="mailto:contact@vivekium.com" className="font-medium text-white underline underline-offset-4">
                    contact@vivekium.com
                  </a>
                </p>
              </article>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
