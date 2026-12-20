"use client";

/**
 * The job posting as a candidate reads it (CONTRACT v10, owner ruling
 * 2026-09-28; shapes in `docs/release/2026-09-vivekium/s4-api-shapes.md`).
 *
 *     JD -> Skills -> Final Job Posting -> Publish
 *
 * `FinalJobPostingPreview` is the recruiter's last look before Publish. It
 * reads `GET .../posting-preview`, so every word it shows (the grade label,
 * the experience band, the narrative) is the server's, and it renders the JD
 * with the same `JdDocument` the public apply page uses for the same markdown.
 *
 * THE SKILL MATRIX IS NOT HERE
 * ----------------------------
 * Must-have, Nice-to-have and Behavioural are the hiring team's own working,
 * like the SWOT: they grade the assessment and no candidate reads them (owner
 * 2026-12-20, W-56). What a candidate reads about skills is what the JD says.
 */

import * as React from "react";

import { apiGet } from "@/lib/api";
import type { PostingPreview } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { JdBlock } from "@/components/job-description";
import { JdDocument } from "@/components/jd-document";
import { ErrorState, LoadingRows } from "@/components/page-primitives";

/** The experience band in the employer page's words ("3 to 5 years
 *  experience"). A job fact the recruiter typed, not an assessment signal. */
export function experienceBandText(
  min: number | null | undefined,
  max: number | null | undefined
): string | null {
  if (min == null && max == null) return null;
  if (min != null && max != null) return `${min} to ${max} years experience`;
  if (min != null) return `${min}+ years experience`;
  return `Up to ${max} years experience`;
}

/** The company narrative in posting order, shared by the preview and the
 *  public apply page so the two cannot disagree. */
export const POSTING_NARRATIVE: {
  key: "about_company" | "work_life" | "benefits";
  title: string;
}[] = [
  { key: "about_company", title: "About the company" },
  { key: "work_life", title: "Work life" },
  { key: "benefits", title: "Benefits" },
];

const PREVIEW_BASE = "/api/v2/assessments/jobs";

/**
 * The recruiter's Final Job Posting: the posting exactly as candidates will
 * read it, placed between the Skills step and Publish.
 *
 * Everything inside the bordered sheet is what a candidate sees. The grade is
 * shown OUTSIDE it, labelled as such: it sizes the assessment and no
 * candidate surface prints it.
 */
export function FinalJobPostingPreview({
  jobId,
  reloadKey = "",
  className,
}: {
  jobId: string;
  /** Changes whenever the JD, the job's details or the skills may have. */
  reloadKey?: string | number;
  className?: string;
}) {
  const [preview, setPreview] = React.useState<PostingPreview | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      setPreview(
        await apiGet<PostingPreview>(`${PREVIEW_BASE}/${jobId}/posting-preview`)
      );
    } catch (error) {
      setLoadError(
        error instanceof Error ? error.message : "The posting preview could not be loaded."
      );
    } finally {
      setLoading(false);
    }
  }, [jobId]);

  React.useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const meta = [preview?.department, preview?.experience_band]
    .filter(Boolean)
    .join(" · ");
  const narrative = POSTING_NARRATIVE.filter((section) =>
    (preview?.[section.key] ?? "").trim()
  );

  return (
    <Card id="final-job-posting" className={cn("mb-6 scroll-mt-6", className)}>
      <CardHeader>
        <CardTitle>Final job posting</CardTitle>
        <CardDescription>
          What candidates will read once the job is published. Your
          must-have, nice-to-have and behavioural skills stay with your team.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        {loading ? (
          <LoadingRows rows={4} label="Loading the posting preview" />
        ) : loadError || !preview ? (
          <ErrorState
            title="The posting preview could not be loaded"
            description={loadError ?? undefined}
            action={
              <Button variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          />
        ) : (
          <>
            <p>
              <span className="font-semibold">Grade:</span> {preview.grade_label}.
              It sets the assessment and is not shown on the posting.
            </p>

            <article
              aria-label="Posting preview"
              className="space-y-6 rounded-xl border border-border p-5 sm:p-6"
            >
              <header className="space-y-1.5">
                {preview.company_name ? (
                  <p className="type-eyebrow">
                    {preview.company_name}
                  </p>
                ) : null}
                <p className="text-balance text-lg font-semibold leading-snug">
                  {preview.title}
                </p>
                {meta ? <p>{meta}</p> : null}
              </header>

              {(preview.jd_markdown ?? "").trim() ? (
                <JdDocument markdown={preview.jd_markdown ?? ""} />
              ) : (
                <p>No job description has been written for this job yet.</p>
              )}

              {narrative.length > 0 ? (
                <div className="space-y-4">
                  {narrative.map((section) => (
                    <JdBlock
                      key={section.key}
                      title={section.title}
                      value={preview[section.key]}
                    />
                  ))}
                </div>
              ) : null}
            </article>
          </>
        )}
      </CardContent>
    </Card>
  );
}
