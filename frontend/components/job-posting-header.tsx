// The head of a public job description: the company's logo (or its
// initials), the role, and one facts row with the level, the pay and the
// workplace (owner walkthrough 2026-12-21). Rendered by the public apply page
// and by the recruiter's Final job posting preview, so the two cannot differ.

import * as React from "react";

import { CompanyMark } from "@/components/company-mark";
import { payRangeLabel, workplaceLabel } from "@/lib/types";

export interface PostingFacts {
  level?: string | null;
  pay_min_inr?: number | null;
  pay_max_inr?: number | null;
  work_mode?: string | null;
  work_location?: string | null;
  experience_band?: string | null;
}

/** The facts the row shows, in order, each only when the job states it. */
export function postingFacts(facts: PostingFacts): { label: string; value: string }[] {
  const rows: { label: string; value: string | null | undefined }[] = [
    { label: "Level", value: facts.level },
    { label: "Compensation", value: payRangeLabel(facts.pay_min_inr, facts.pay_max_inr) },
    { label: "Location", value: workplaceLabel(facts.work_mode, facts.work_location) },
    { label: "Experience", value: facts.experience_band },
  ];
  return rows.filter((row): row is { label: string; value: string } => Boolean(row.value));
}

export function JobPostingHeader({
  title,
  companyName,
  department,
  logoUrl,
  facts,
  headingLevel = 1,
}: {
  title: string;
  companyName?: string | null;
  department?: string | null;
  /** The logo path relative to the API base, when the profile has one; else initials show. */
  logoUrl?: string | null;
  facts: PostingFacts;
  /** 1 on the public page; the preview sits inside a page with its own h1. */
  headingLevel?: 1 | 2;
}) {
  const Heading = headingLevel === 1 ? "h1" : "h2";
  const meta = [companyName, department].filter(Boolean).join(" · ");
  const rows = postingFacts(facts);
  return (
    <header className="space-y-5">
      <div className="flex items-start gap-4">
        <CompanyMark name={companyName} logoUrl={logoUrl} />
        <div className="min-w-0">
          <Heading className="text-2xl font-semibold sm:text-3xl">{title}</Heading>
          {meta ? <p className="mt-2 text-sm">{meta}</p> : null}
        </div>
      </div>
      {rows.length > 0 ? (
        <dl
          aria-label="Job facts"
          className="grid gap-x-6 gap-y-3 rounded-xl border border-border p-4 text-sm sm:grid-cols-2 lg:grid-cols-4"
        >
          {rows.map((row) => (
            <div key={row.label} className="min-w-0">
              <dt>{row.label}</dt>
              <dd className="break-words font-semibold">{row.value}</dd>
            </div>
          ))}
        </dl>
      ) : null}
    </header>
  );
}
