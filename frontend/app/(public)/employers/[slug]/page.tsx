import type { Metadata } from "next";

import { notFound } from "next/navigation";

import { readPublic } from "@/lib/public-read";
import { publicPageMetadata } from "@/lib/site";

import { EmployerProfile } from "./employer-profile";

const readEmployer = (slug: string) => readPublic<{ name: string }>(`/employers/${encodeURIComponent(slug)}`);

// One employer's public page (2026-09-05 add-features spec, "Employer Page &
// Content"), named as the company writes its name. The slug is the company
// name in URL form, so it names the page when the employer cannot be read.
export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const employer = await readEmployer(slug);
  if (employer.state === "missing") return { title: "Employer page not found" };
  const name =
    employer.state === "found"
      ? employer.data.name
      : slug
          .split("-")
          .filter(Boolean)
          .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
          .join(" ");
  return publicPageMetadata({
    // The slug IS the canonical path segment, so the canonical URL needs no
    // fetch either. Relative, resolved against `metadataBase`.
    path: `/employers/${slug}`,
    title: name || "Employer",
    description: `Company profile and open roles at ${name || "this employer"}.`,
  });
}

export default async function EmployerSlugPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  if ((await readEmployer(slug)).state === "missing") notFound();
  return (
    <main id="main">
      <EmployerProfile slug={slug} />
    </main>
  );
}
