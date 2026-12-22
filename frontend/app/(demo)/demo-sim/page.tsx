"use client";

import * as React from "react";
import Link from "next/link";
import { Building2, Handshake, Mail, ShieldCheck, UserRound, type LucideIcon } from "lucide-react";

import { Logo } from "@/components/brand";
import { LoadingCards, MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { update, useDemo, useLoaded } from "@/lib/demo-sim/store";
import type { Persona, Portal } from "@/lib/demo-sim/types";
import { companyHome } from "@/lib/demo-sim/workspace";
import { HOME, signIn } from "@/lib/demo-backend/session";

const PORTALS: { portal: Portal; title: string; about: string; icon: LucideIcon }[] = [
  { portal: "candidate", title: "Candidate", about: "Find a job, apply, take the assessment and follow the result.", icon: UserRound },
  { portal: "company", title: "Company Workspace", about: "See the jobs, the applicants and the emails from each role in a hiring team.", icon: Building2 },
  { portal: "bd", title: "Business Development", about: "Find companies that are hiring and follow each one to a signed agreement.", icon: Handshake },
  { portal: "provider", title: "Provider", about: "Look across every customer workspace on the platform.", icon: ShieldCheck },
];

export default function DemoHub() {
  const state = useDemo();
  const loaded = useLoaded();

  /** Sign in as this person, then open the product where they would land. */
  const enter = (persona: Persona) => {
    update((draft) => {
      draft.session[persona.portal] = persona.id;
    });
    signIn({ portal: persona.portal, personaId: persona.id });
    const leader = persona.portal === "company" && companyHome(state, persona.id).endsWith("/leadership");
    window.location.assign(leader ? "/org/leadership" : HOME[persona.portal]);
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
            {PORTALS.map(({ portal, title, about, icon: Icon }) => (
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
                          onClick={() => enter(persona)}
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
            <Link href="/register">Start as a new candidate</Link>
          </Button>
        </div>
      </main>
    </>
  );
}
