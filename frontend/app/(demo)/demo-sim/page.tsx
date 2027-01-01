"use client";

import * as React from "react";
import Link from "next/link";
import { Building2, Mail, UserRound, type LucideIcon } from "lucide-react";

import { Logo } from "@/components/brand";
import { LoadingCards, MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { IconTile } from "@/components/site/primitives";
import { Button } from "@/components/ui/button";
import { update, useDemo, useLoaded } from "@/lib/demo-sim/store";
import type { Persona, Portal } from "@/lib/demo-sim/types";
import { companyHome } from "@/lib/demo-sim/workspace";
import { HOME, signIn } from "@/lib/demo-backend/session";
import { currentNextPath, withNext } from "@/lib/next-destination";

const PORTALS: { portal: Portal; title: string; about: string; icon: LucideIcon }[] = [
  { portal: "candidate", title: "Candidate", about: "Find a job, apply, take the assessment and follow the result.", icon: UserRound },
  { portal: "company", title: "Company Workspace", about: "See the jobs, the applicants and the emails from each role in a hiring team.", icon: Building2 },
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
    const invitation = persona.portal === "candidate" ? currentNextPath() : null;
    window.location.assign(invitation ?? (leader ? "/org/leadership" : HOME[persona.portal]));
  };

  return (
    <>
      <SkipToContent />
      <main id={MAIN_CONTENT_ID} tabIndex={-1} className="outline-none">
        {/* The website's rhythm: a white opening, then a pale violet section of 20px cards. */}
        <div className="bg-surface">
          <div className="mx-auto max-w-[1248px] px-6 py-10 lg:py-16">
            <Logo height={38} />
            <h1 className="mt-8 type-section-title text-ink">Try Vivekium as anyone in the story</h1>
            <p className="mt-4 max-w-3xl type-lead text-muted-foreground">
              Choose a portal and a person. Everything works, and the people, companies and emails are all invented. What
              you add stays in this browser. If you add a public GitHub link, your browser asks GitHub for that repository.
            </p>
          </div>
        </div>

        <div className="bg-secondary">
          <div className="mx-auto max-w-[1248px] px-6 py-10 lg:py-14">
            {loaded ? (
              <div className="grid gap-6">
                {PORTALS.map(({ portal, title, about, icon: Icon }) => (
                  <section
                    key={portal}
                    aria-labelledby={`portal-${portal}`}
                    className="grid gap-5 rounded-2xl border border-border bg-surface p-5 sm:p-7 lg:grid-cols-[18rem_minmax(0,1fr)]"
                  >
                    <div>
                      <IconTile>
                        <Icon />
                      </IconTile>
                      <h2 id={`portal-${portal}`} className="mt-4 text-subheading font-semibold text-ink">
                        {title}
                      </h2>
                      <p className="mt-2 text-sm text-muted-foreground">{about}</p>
                    </div>
                    <ul className="grid gap-3 sm:grid-cols-2">
                      {state.personas
                        .filter((persona) => persona.portal === portal)
                        .map((persona) => (
                          <li key={persona.id}>
                            <button
                              type="button"
                              onClick={() => enter(persona)}
                              className="flex h-full w-full flex-col justify-start rounded-xl border border-input bg-surface p-4 text-left text-sm text-muted-foreground transition-colors hover:border-violet-600 hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                            >
                              <span className="block font-display text-base font-semibold text-violet-600">{persona.role}</span>
                              <span className="block font-semibold text-ink">{persona.name}</span>
                              <span className="mt-2 block">{persona.about}</span>
                            </button>
                          </li>
                        ))}
                    </ul>
                  </section>
                ))}
              </div>
            ) : (
              <LoadingCards count={2} label="Loading portals" />
            )}

            <div className="mt-8 flex flex-wrap gap-3">
              <Button asChild variant="outline">
                <Link href="/demo-sim/emails">
                  <Mail aria-hidden="true" /> See every email
                </Link>
              </Button>
              <Button asChild variant="outline">
                <Link href={loaded ? withNext("/register", currentNextPath()) : "/register"}>Start as a new candidate</Link>
              </Button>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}
