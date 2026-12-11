import { Mail, MapPin } from "lucide-react";

import { REQUEST_ACCESS_HREF } from "@/lib/site";

import { Band, BandHeading } from "./band";

/**
 * Initials in a circle, name and role only: each person confirms their text
 * in writing and consents to a photograph before either appears (V-41).
 */
const PEOPLE = [
  { initials: "MM", name: "Manjunath Sastry Madugula", role: "Founder" },
  { initials: "SK", name: "Saravan Kumar M K", role: "Founding engineer" },
] as const;

/** Company (/company): who is behind Vivekium. */
export function CompanySection() {
  return (
    <Band id="company" tone="canvas" labelledBy="company-title">
      <BandHeading
        as="h1" id="company-title" eyebrow="Company" title="Built by a leader who has sat in the chair." />
      <div className="mt-10 grid gap-5 min-[920px]:grid-cols-2">
        {PEOPLE.map((person) => (
          <article key={person.name} className="flex items-center gap-4 rounded-xl border border-border bg-surface p-6">
            <span
              aria-hidden="true"
              className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-navy-600 text-subheading text-white"
            >
              {person.initials}
            </span>
            <div>
              <h3 className="text-subheading text-ink">{person.name}</h3>
              <p className="mt-1 type-eyebrow text-teal-700">{person.role}</p>
            </div>
          </article>
        ))}
        <article className="rounded-xl border border-border bg-surface p-6">
          <h3 className="text-subheading text-ink">The technical team</h3>
          <p className="mt-3 type-prose text-ink">
            A team of engineering graduates builds and runs Vivekium, from the agents to the screens you use.
          </p>
        </article>
        <address className="rounded-xl border border-border bg-surface p-6 not-italic">
          <p className="flex gap-3 text-ink">
            <MapPin className="mt-1 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
            <span>
              <span className="block font-semibold">Varpitech Private Limited</span>
              WeWork, Tower #9, Floor #13, Raheja Mindspace, Hitec City, Hyderabad, 500081
            </span>
          </p>
          <p className="mt-4 flex items-center gap-3">
            <Mail className="h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
            <a
              href={REQUEST_ACCESS_HREF}
              className="rounded-sm font-medium text-ink underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              contact@vivekium.com
            </a>
          </p>
        </address>
      </div>
    </Band>
  );
}
