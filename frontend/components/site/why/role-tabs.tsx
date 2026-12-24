"use client";

import { useRef, useState, type ComponentType, type KeyboardEvent } from "react";

import { RoleCeo, RoleChro, RoleManager, RoleRecruiter, type SceneProps } from "@/components/illustrations";
import { Card, CardTitle } from "@/components/site/primitives";
import { cn } from "@/lib/utils";

type Role = { tab: string; Picture: ComponentType<SceneProps>; alt: string; without: string; with: string };

/** Owner brief 2026-12-24, Why and How page, "Text for all four tabs". */
export const ROLES: Role[] = [
  {
    tab: "CEO and business heads",
    Picture: RoleCeo,
    alt: "A chief executive with a clear view of where the business is heading",
    without:
      "You meet candidates with little more than a CV and a recruiter’s summary, and the opening interview is spent finding out who the person is.",
    with: "For a candidate who has completed the assessment, you can read a V-HINT Analysis before the meeting. You know how the candidate matches where the business is heading, what they are likely to deliver, and which questions are worth your time.",
  },
  {
    tab: "CHRO and HR leaders",
    Picture: RoleChro,
    alt: "An HR leader reads every person on the same four parameters",
    without:
      "Each function fills roles its own way, evidence is scattered across emails and spreadsheets, and an appointment that goes wrong is hard to explain afterwards.",
    with: "Every role is read on the same four parameters. Each completed assessment leads to its own V-HINT Analysis, with background verification in the same report.",
  },
  {
    tab: "Hiring managers",
    Picture: RoleManager,
    alt: "A hiring manager meets a candidate with the evidence and the open questions in hand",
    without:
      "You sit through interviews with candidates who were never right for the role, and you have to defend a choice built on impressions.",
    with: "You define what the role needs once and confirm it. You then meet people with the evidence, the reasons and the open questions in front of you.",
  },
  {
    tab: "Recruiters",
    Picture: RoleRecruiter,
    alt: "A recruiter brings leaders one clear analysis instead of a pile of CVs",
    without:
      "You spend most of the week reading CVs, scheduling screening calls and chasing feedback, with little time left for the candidates who matter.",
    with: "You bring your leaders one clear analysis for each person who completed the assessment, and spend your time moving the right conversations forward.",
  },
];

const PANEL_ID = "role-panel";
const tabId = (i: number) => `role-tab-${i}`;

/**
 * WAI-ARIA tabs with automatic activation: arrow keys move and select,
 * Home and End jump to the ends, only the selected tab is in the tab order.
 */
export function RoleTabs() {
  const [active, setActive] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const role = ROLES[active];

  function select(i: number) {
    setActive(i);
    tabs.current[i]?.focus();
  }

  function onKeyDown(e: KeyboardEvent) {
    const last = ROLES.length - 1;
    const next =
      e.key === "ArrowRight" ? (active === last ? 0 : active + 1)
      : e.key === "ArrowLeft" ? (active === 0 ? last : active - 1)
      : e.key === "Home" ? 0
      : e.key === "End" ? last
      : null;
    if (next === null) return;
    e.preventDefault();
    select(next);
  }

  return (
    <div className="flex flex-col gap-7">
      <div role="tablist" aria-label="What changes for you" className="flex flex-wrap gap-2.5" onKeyDown={onKeyDown}>
        {ROLES.map((r, i) => (
          <button
            key={r.tab}
            ref={(el) => {
              tabs.current[i] = el;
            }}
            id={tabId(i)}
            type="button"
            role="tab"
            aria-selected={i === active}
            aria-controls={PANEL_ID}
            tabIndex={i === active ? 0 : -1}
            onClick={() => setActive(i)}
            className={cn(
              "min-h-[44px] rounded-full border px-5 py-2 text-site-lg font-semibold transition-colors focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-violet-200 focus-visible:ring-offset-2 focus-visible:ring-offset-surface motion-reduce:transition-none",
              i === active
                ? "border-violet-600 bg-violet-600 text-white"
                : "border-violet-200 bg-surface text-ink hover:border-violet-600 hover:bg-violet-50",
            )}
          >
            {r.tab}
          </button>
        ))}
      </div>

      <div
        id={PANEL_ID}
        role="tabpanel"
        aria-labelledby={tabId(active)}
        tabIndex={0}
        className="grid gap-[22px] rounded-2xl focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-violet-200 focus-visible:ring-offset-4 focus-visible:ring-offset-surface md:grid-cols-2 xl:grid-cols-[1.25fr_1fr_1fr]"
      >
        <div className="flex min-h-[240px] items-end overflow-hidden rounded-2xl bg-violet-50 md:col-span-2 md:max-h-[360px] xl:col-span-1 xl:max-h-none">
          <role.Picture title={role.alt} className="block h-full w-full" />
        </div>
        <Card className="p-7">
          <CardTitle>Without Vivekium</CardTitle>
          <p className="text-lg leading-relaxed text-muted-foreground">{role.without}</p>
        </Card>
        <Card highlight className="p-7">
          <CardTitle>With Vivekium</CardTitle>
          <p className="text-lg leading-relaxed">{role.with}</p>
        </Card>
      </div>
    </div>
  );
}
