"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, Handshake, Mail, Megaphone, ShieldCheck, UserRound, type LucideIcon } from "lucide-react";

import { Logo } from "@/components/brand";
import { LoadingCards, MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { update, useDemo, useLoaded } from "@/lib/demo-sim/store";
import type { Persona, Portal } from "@/lib/demo-sim/types";

const PORTALS: { portal: Portal; title: string; about: string; icon: LucideIcon; href: string }[] = [
  { portal: "candidate", title: "Candidate", about: "Find a job, apply, take the assessment and follow the result.", icon: UserRound, href: "/demo-sim/candidate" },
  { portal: "company", title: "Company Workspace", about: "See the jobs, the applicants and the emails from each role in a hiring team.", icon: Building2, href: "/demo-sim/company" },
  { portal: "leader", title: "Leader guest", about: "Answer a few questions about a role from an emailed link, before any candidate hears of it.", icon: Megaphone, href: "/demo-sim/leader" },
  { portal: "bd", title: "Business Development", about: "Find companies that are hiring and follow each one to a signed agreement.", icon: Handshake, href: "/demo-sim/bd" },
  { portal: "provider", title: "Provider", about: "Look across every customer workspace on the platform.", icon: ShieldCheck, href: "/demo-sim/provider" },
];

export default function DemoHub() {
  const state = useDemo();
  const loaded = useLoaded();
  const router = useRouter();

  const enter = (persona: Persona, href: string) => {
    const signedOut = persona.portal === "candidate" && !state.candidates.some((c) => c.id === persona.id);
    if (!signedOut) {
      update((draft) => {
        draft.session[persona.portal] = persona.id;
      });
    }
    // A leader has no portal of their own: their way in is the link in the email.
    const invites = Object.values(state.hiring.setups).flatMap((setup) => (setup.brief.confirmedAt ? [] : setup.invites));
    const invite = invites.find((item) => item.email === persona.email && !item.revokedAt);
    router.push(signedOut ? "/demo-sim/sign-up" : persona.portal !== "leader" ? href : invite ? `${href}/${invite.token}` : "/demo-sim/emails");
  };

  return (
    <>
      <SkipToContent />
      <main id={MAIN_CONTENT_ID} tabIndex={-1} className="mx-auto max-w-6xl px-4 py-10 outline-none sm:px-6 lg:py-16">
        <Logo height={38} />
        <h1 className="mt-8 type-section-title">Try Vivekium as anyone in the story</h1>
        <p className="mt-4 type-lead">
          Choose a portal and a person. Everything works and nothing leaves this browser: the people, companies and
          emails are all invented.
        </p>

        {loaded ? (
          <div className="mt-10 divide-y divide-border rounded-xl border border-border bg-surface">
            {PORTALS.map(({ portal, title, about, icon: Icon, href }) => (
              <section key={portal} aria-labelledby={`portal-${portal}`} className="grid gap-5 p-5 sm:p-7 lg:grid-cols-[18rem_minmax(0,1fr)]">
                <div>
                  <h2 id={`portal-${portal}`} className="flex items-center gap-2.5 text-subheading font-semibold">
                    <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                    {title}
                  </h2>
                  <p className="mt-2 text-sm">{about}</p>
                </div>
                <ul className="grid gap-3 sm:grid-cols-2">
                  {state.personas
                    .filter((persona) => persona.portal === portal)
                    .map((persona) => (
                      <li key={persona.id}>
                        <button
                          type="button"
                          onClick={() => enter(persona, href)}
                          className="flex h-full w-full flex-col justify-start rounded-lg border border-input p-4 text-left text-sm transition-colors hover:border-field-hover hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          <span className="block font-semibold">{persona.role}</span>
                          <span className="block">{persona.name}</span>
                          <span className="mt-2 block">{persona.about}</span>
                        </button>
                      </li>
                    ))}
                </ul>
              </section>
            ))}
          </div>
        ) : (
          <LoadingCards count={4} className="mt-10" label="Loading portals" />
        )}

        <div className="mt-8 flex flex-wrap gap-3">
          <Button asChild variant="outline">
            <Link href="/demo-sim/emails">
              <Mail aria-hidden="true" /> See every email
            </Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/demo-sim/sign-up">Start as a new candidate</Link>
          </Button>
        </div>
      </main>
    </>
  );
}
