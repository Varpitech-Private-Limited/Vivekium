import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { mayBeSignedIn, readPublic } from "@/lib/public-read";
import { APP_URL, publicPageMetadata } from "@/lib/site";

type Params = { params: Promise<{ job_uuid: string }> };

const readJob = async ({ params }: Params) =>
  readPublic<{ title: string; company_name: string | null }>(`/jobs/public/${encodeURIComponent((await params).job_uuid)}`);

/**
 * The page is a Client Component, so its layout names the tab and the share
 * card, with the job's title and company as the page itself shows them. A job
 * that cannot be read leaves the plain title.
 *
 * INDEXABLE, AND STATED RATHER THAN INHERITED. Every other unauthenticated
 * route in this product is token-addressed and carries noindex, so the absence
 * of a robots directive here would read as an oversight rather than a
 * decision. This page is the opposite case: it renders a full job description
 * to an unauthenticated visitor, it is the destination every employer page
 * links to, and it carries JobPosting structured data. It is meant to be found.
 */
export async function generateMetadata(route: Params): Promise<Metadata> {
  const job = await readJob(route);
  // Next marks a 404 noindex by itself.
  if (job.state === "missing") return { title: (await mayBeSignedIn()) ? "Apply" : "This job is not available" };
  const robots = { index: true, follow: true };
  if (job.state !== "found") return { title: "Apply", robots };
  const title = job.data.company_name ? `${job.data.title} at ${job.data.company_name}` : job.data.title;
  return {
    ...publicPageMetadata({
      // The product host serves this page, not the site that `metadataBase` names.
      path: `${APP_URL}/apply/${encodeURIComponent((await route.params).job_uuid)}`,
      title,
      description: `Read the job description and apply: ${title}.`,
    }),
    robots,
  };
}

export default async function ApplyLayout({ children, params }: Params & { children: React.ReactNode }) {
  // A signed-in candidate may still open a job the public link no longer
  // shows (the time to edit an application), so the page decides for them.
  if ((await readJob({ params })).state === "missing" && !(await mayBeSignedIn())) notFound();
  return children;
}
