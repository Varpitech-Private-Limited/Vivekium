// Demo backend routes anyone may call: the public employer pages
// (backend/app/api/employer_pages.py), a company's logo, and the two signals a
// public page sends. See ../README.md.
import { findCompany } from "@/lib/demo-sim/actions";
import { getState } from "@/lib/demo-sim/store";
import type { Company, DemoState } from "@/lib/demo-sim/types";
import { storedBlob } from "../blobs";
import { refuse, reply, route } from "../router";
import { postingWindow } from "./candidate-common";
import { companySlug, logoOf, origin, workspaceOf } from "./workspace-shared";
import { experienceOf } from "./jobs-shared";
import { setupOf } from "@/lib/demo-sim/hiring";

const domain = (s: DemoState, company: Company) =>
  workspaceOf(s, company.id)?.website?.replace(/^https?:\/\/(www\.)?/, "").replace(/\/.*$/, "") || null;

const card = (s: DemoState, company: Company) => ({
  slug: companySlug(company),
  name: company.name,
  industry: company.industry || null,
  website_domain: domain(s, company),
});

route("GET", "/employers", ({ query }) => {
  const s = getState();
  const term = (query.get("search") ?? "").trim().toLowerCase();
  const page = Math.max(1, Number(query.get("page") ?? 1) || 1);
  const size = Math.min(50, Math.max(1, Number(query.get("page_size") ?? 20) || 20));
  const found = s.companies
    .filter((company) => [company.name, company.industry].some((text) => text.toLowerCase().includes(term)))
    .sort((a, b) => a.name.localeCompare(b.name));
  return { employers: found.slice((page - 1) * size, page * size).map((company) => card(s, company)), total: found.length, page, page_size: size };
});

route("GET", "/employers/:slug", ({ params }) => {
  const s = getState();
  const company = s.companies.find((item) => companySlug(item) === params.slug);
  if (!company) throw refuse(404, "Employer page not found");
  return {
    ...card(s, company),
    about_company: company.about || null,
    work_life: company.culture || null,
    benefits: company.benefits || null,
    open_roles: s.jobs
      .filter((job) => job.companyId === company.id && job.status === "Open" && postingWindow(job).status === "active")
      .sort((a, b) => b.postedAt.localeCompare(a.postedAt))
      .map((job) => {
        const [least, most] = experienceOf(job, setupOf(s, job.id));
        return {
          id: job.id,
          title: job.title,
          department: job.department || null,
          experience_min_years: least,
          experience_max_years: most,
          apply_path: `/apply/${job.id}`,
          apply_url: `${origin()}/apply/${job.id}`,
        };
      }),
  };
});

route("GET", "/companies/logos/:id", ({ params }) => {
  const s = getState();
  const logo = findCompany(s, params.id) && logoOf(s, params.id);
  const blob = logo ? storedBlob(logo.key) : undefined;
  if (!logo || !blob) throw refuse(404, "No logo");
  return reply(200, blob, { "Content-Type": logo.type });
});

/** Typing on a sign-in or apply form wakes the server. There is none to wake here. */
route("GET", "/api/health/wake", () => ({ status: "ok" }));
route("POST", "/telemetry/landing-view", () => reply(204));
route("POST", "/telemetry/client-error", () => reply(204));
