"use client";

// Company Profile (owner walkthrough 2026-12-21).
//
// Three parts, top to bottom: the company facts form that starts the research,
// the logo shown on public job pages, and the three sections candidates read
// beside every job. The research is dispatched on the server (it reads the
// company's website and the web, then writes, which takes minutes), so the
// page polls for the draft. A draft is never saved by itself: it fills the
// fields, and the person saves what they keep. Saved sections reach jobs
// created afterwards; existing jobs keep their snapshot.

import * as React from "react";
import { ExternalLink, ImageUp, Loader2, Save, Search, Trash2 } from "lucide-react";

import { apiDelete, apiGet, apiPatch, apiPost, apiPut, apiUpload } from "@/lib/api";
import { uploadDirect } from "@/lib/direct-upload";
import {
  EMPLOYEE_BANDS,
  type CompanyFacts,
  type CompanyProfile,
  type CompanyProfileResearch,
  type CompanyProfileResearchStart,
} from "@/lib/types";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { useToast } from "@/components/ui/toast";
import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { FormField } from "@/components/ui/form";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { CompanyMark } from "@/components/company-mark";
import { ErrorState, LoadingRows, Section } from "@/components/page-primitives";

type Sections = { about_company: string; work_life: string; benefits: string };
type FactsForm = Record<keyof CompanyFacts, string>;

const SECTIONS: { key: keyof Sections; label: string }[] = [
  { key: "about_company", label: "About the company" },
  { key: "work_life", label: "Work life" },
  { key: "benefits", label: "Benefits" },
];

const FACT_FIELDS: { key: Exclude<keyof CompanyFacts, "employee_band">; label: string; placeholder?: string }[] = [
  { key: "company_name", label: "Company name" },
  { key: "website", label: "Website", placeholder: "example.com" },
  { key: "headquarters", label: "Headquarters", placeholder: "City, country" },
  { key: "industry", label: "Industry" },
  { key: "branches", label: "Branches", placeholder: "Other cities, separated by commas" },
];

/** How often, and for how long, the page asks whether the draft is ready. */
export const POLL_MS = 3000;
const POLL_LIMIT_MS = 8 * 60 * 1000;

const LOGO_ACCEPT = "image/png,image/jpeg,image/svg+xml,image/webp,.png,.jpg,.jpeg,.svg,.webp";

const sectionsOf = (profile: CompanyProfile | null): Sections => ({
  about_company: profile?.about_company ?? "",
  work_life: profile?.work_life ?? "",
  benefits: profile?.benefits ?? "",
});

const factsOf = (profile: CompanyProfile | null): FactsForm => ({
  company_name: profile?.company_name ?? "",
  website: profile?.website ?? "",
  headquarters: profile?.headquarters ?? "",
  industry: profile?.industry ?? "",
  branches: profile?.branches ?? "",
  employee_band: profile?.employee_band ?? "",
});

const factsBody = (facts: FactsForm): CompanyFacts => ({
  company_name: facts.company_name.trim(),
  website: facts.website.trim() || null,
  headquarters: facts.headquarters.trim() || null,
  industry: facts.industry.trim() || null,
  branches: facts.branches.trim() || null,
  employee_band: facts.employee_band || null,
});

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const errorText = (error: unknown) =>
  error instanceof Error ? error.message : "The request did not complete.";

export default function CompanyProfilePage() {
  const { toast } = useToast();
  const { can } = usePermissions();
  const canEdit = can(CAP.editCompanyProfile);

  const [profile, setProfile] = React.useState<CompanyProfile | null>(null);
  const [facts, setFacts] = React.useState<FactsForm>(factsOf(null));
  const [sections, setSections] = React.useState<Sections>(sectionsOf(null));
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [savingFacts, setSavingFacts] = React.useState(false);
  const [savingSections, setSavingSections] = React.useState(false);
  const [researching, setResearching] = React.useState(false);
  const [research, setResearch] = React.useState<CompanyProfileResearch | null>(null);
  const [researchError, setResearchError] = React.useState<string | null>(null);
  const [logoBusy, setLogoBusy] = React.useState(false);
  const [logoError, setLogoError] = React.useState<string | null>(null);
  const logoInput = React.useRef<HTMLInputElement>(null);
  // Polling stops when the page goes away.
  const alive = React.useRef(true);
  React.useEffect(() => {
    alive.current = true; // React Strict Mode mounts, cleans up and mounts again.
    return () => void (alive.current = false);
  }, []);

  const adopt = React.useCallback((next: CompanyProfile, withSections = true) => {
    setProfile(next);
    setFacts(factsOf(next));
    if (withSections) setSections(sectionsOf(next));
  }, []);

  const load = React.useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      adopt(await apiGet<CompanyProfile>("/companies/me/profile"));
    } catch (error) {
      setLoadError(errorText(error));
    } finally {
      setLoading(false);
    }
  }, [adopt]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const saved = sectionsOf(profile);
  const sectionsDirty = SECTIONS.some(({ key }) => sections[key] !== saved[key]);
  const nameMissing = !facts.company_name.trim();

  const saveFacts = async () => {
    setSavingFacts(true);
    try {
      adopt(await apiPut<CompanyProfile>("/companies/me/profile/facts", factsBody(facts)), false);
      toast({ title: "Company details saved" });
    } catch (error) {
      toast({ title: "Save failed", description: errorText(error), variant: "destructive" });
    } finally {
      setSavingFacts(false);
    }
  };

  const runResearch = async () => {
    setResearching(true);
    setResearch(null);
    setResearchError(null);
    try {
      const started = await apiPost<CompanyProfileResearchStart>(
        "/companies/me/profile/research",
        factsBody(facts)
      );
      adopt(started.profile, false);
      const deadline = Date.now() + POLL_LIMIT_MS;
      for (;;) {
        await wait(POLL_MS);
        if (!alive.current) return;
        const result = await apiGet<CompanyProfileResearch>(
          `/companies/me/profile/research/${started.task_id}`
        );
        if (result.status === "pending") {
          if (Date.now() < deadline) continue;
          setResearchError("The research is taking longer than expected. Try again in a few minutes.");
          return;
        }
        setResearch(result);
        if (result.status === "failed" || result.degraded) {
          setResearchError(result.message ?? "The research could not produce a draft.");
          return;
        }
        // Fill only what was written; a section the research could not write
        // keeps the text already there, with the reason beside it.
        setSections((current) => ({
          about_company: result.about_company || current.about_company,
          work_life: result.work_life || current.work_life,
          benefits: result.benefits || current.benefits,
        }));
        toast({ title: "Draft ready", description: "Review the sections, then save the profile." });
        return;
      }
    } catch (error) {
      setResearchError(errorText(error));
    } finally {
      if (alive.current) setResearching(false);
    }
  };

  const saveSections = async () => {
    setSavingSections(true);
    try {
      // Empty string -> null so a cleared section is genuinely cleared.
      const next = await apiPatch<CompanyProfile>("/companies/me/profile", {
        about_company: sections.about_company.trim() || null,
        work_life: sections.work_life.trim() || null,
        benefits: sections.benefits.trim() || null,
      });
      adopt(next);
      setResearch(null);
      toast({
        title: "Company profile saved",
        description: "New jobs will use this text. Existing jobs are unchanged.",
      });
    } catch (error) {
      toast({ title: "Save failed", description: errorText(error), variant: "destructive" });
    } finally {
      setSavingSections(false);
    }
  };

  const uploadLogo = async (file: File) => {
    setLogoBusy(true);
    setLogoError(null);
    try {
      const form = new FormData();
      form.append("upload_id", await uploadDirect("company-logo", file));
      adopt(await apiUpload<CompanyProfile>("/companies/me/profile/logo", form), false);
      toast({ title: "Logo saved" });
    } catch (error) {
      setLogoError(errorText(error));
    } finally {
      setLogoBusy(false);
      if (logoInput.current) logoInput.current.value = "";
    }
  };

  const removeLogo = async () => {
    setLogoBusy(true);
    setLogoError(null);
    try {
      adopt(await apiDelete<CompanyProfile>("/companies/me/profile/logo"), false);
    } catch (error) {
      setLogoError(errorText(error));
    } finally {
      setLogoBusy(false);
    }
  };

  if (loading) {
    return (
      <div>
        <PageHeader title="Company Profile" />
        <LoadingRows rows={4} label="Loading company profile" />
      </div>
    );
  }
  if (loadError) {
    return (
      <div>
        <PageHeader title="Company Profile" />
        <ErrorState
          title="Could not load the company profile"
          description={loadError}
          action={
            <Button variant="outline" onClick={() => void load()}>
              Try again
            </Button>
          }
        />
      </div>
    );
  }

  const busy = researching || savingFacts;

  return (
    <div className="space-y-6">
      <PageHeader title="Company Profile" />
      <ReadOnlyNotice canEdit={canEdit} resource="the company profile" />

      <Section title="Company details">
        <p className="mb-5 text-body">
          These details identify the company. Research company reads its website and
          reputable public sources, then drafts the three sections below for you to review.
        </p>
        <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
          {FACT_FIELDS.map((field) => (
            <FormField
              key={field.key}
              label={field.label}
              htmlFor={`fact-${field.key}`}
              required={field.key === "company_name"}
              className={field.key === "branches" ? "sm:col-span-2" : undefined}
            >
              <Input
                id={`fact-${field.key}`}
                value={facts[field.key]}
                placeholder={field.placeholder}
                readOnly={!canEdit || field.key === "company_name"}
                disabled={busy}
                onChange={(event) => setFacts({ ...facts, [field.key]: event.target.value })}
              />
            </FormField>
          ))}
          <FormField label="Number of employees" htmlFor="fact-employee_band">
            <Select
              value={facts.employee_band || undefined}
              disabled={!canEdit || busy}
              onValueChange={(value) => setFacts({ ...facts, employee_band: value })}
            >
              <SelectTrigger id="fact-employee_band">
                <SelectValue placeholder="Choose a range" />
              </SelectTrigger>
              <SelectContent>
                {EMPLOYEE_BANDS.map((band) => (
                  <SelectItem key={band} value={band}>
                    {band}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </FormField>
        </div>

        {canEdit ? (
          <div className="mt-6 flex flex-wrap gap-2">
            <Button className="gap-1.5" disabled={busy || nameMissing} onClick={() => void runResearch()}>
              {researching ? (
                <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
              ) : (
                <Search className="h-4 w-4" aria-hidden="true" />
              )}
              {researching ? "Researching" : "Research company"}
            </Button>
            <Button
              variant="outline"
              className="gap-1.5"
              disabled={busy || nameMissing}
              onClick={() => void saveFacts()}
            >
              <Save className="h-4 w-4" aria-hidden="true" /> Save details
            </Button>
          </div>
        ) : null}

        <div aria-live="polite">
          {researching ? (
            <p role="status" className="mt-4 rounded-lg border border-border bg-secondary/40 p-4 text-sm">
              Reading the company website and public sources, then writing the draft. This
              usually takes one to three minutes; you can keep working on this page.
            </p>
          ) : null}
          {researchError ? (
            <p role="alert" className="mt-4 text-sm text-destructive">
              {researchError}
            </p>
          ) : null}
        </div>
      </Section>

      <Section title="Logo">
        <p className="mb-5 text-body">
          Shown on your public job pages beside the job title, in place of the company initials.
        </p>
        <div className="flex flex-wrap items-center gap-5">
          <CompanyMark name={profile?.company_name} logoUrl={profile?.logo_url} className="h-20 w-20" />
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap gap-2">
                <input
                  ref={logoInput}
                  id="company-logo"
                  type="file"
                  accept={LOGO_ACCEPT}
                  className="sr-only"
                  aria-label="Choose a logo file"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) void uploadLogo(file);
                  }}
                />
                <Button
                  variant="outline"
                  className="gap-1.5"
                  disabled={logoBusy}
                  onClick={() => logoInput.current?.click()}
                >
                  {logoBusy ? (
                    <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
                  ) : (
                    <ImageUp className="h-4 w-4" aria-hidden="true" />
                  )}
                  {profile?.logo_url ? "Replace logo" : "Upload logo"}
                </Button>
                {profile?.logo_url ? (
                  <Button variant="ghost" className="gap-1.5" disabled={logoBusy} onClick={() => void removeLogo()}>
                    <Trash2 className="h-4 w-4" aria-hidden="true" /> Remove
                  </Button>
                ) : null}
              </div>
              <p className="text-sm">PNG, JPEG, SVG or WebP, up to 1 MB.</p>
              {logoError ? (
                <p role="alert" className="text-sm text-destructive">
                  {logoError}
                </p>
              ) : null}
            </div>
          ) : null}
        </div>
      </Section>

      <Section title="About the company and its benefits">
        <p className="mb-5 text-body">
          Candidates read these sections on every job you post. Saving changes the jobs you
          create afterwards; jobs already created keep their text.
        </p>
        <div className="space-y-5">
          {SECTIONS.map((section) => {
            const note = research?.section_messages?.[section.key];
            return (
              <FormField
                key={section.key}
                label={section.label}
                htmlFor={`profile-${section.key}`}
                hint={note}
              >
                <Textarea
                  id={`profile-${section.key}`}
                  rows={7}
                  readOnly={!canEdit}
                  disabled={researching}
                  value={sections[section.key]}
                  onChange={(event) => setSections({ ...sections, [section.key]: event.target.value })}
                />
              </FormField>
            );
          })}
        </div>

        {research?.sources.length ? (
          <details className="mt-5 rounded-lg border border-border p-4 text-sm">
            <summary className="cursor-pointer font-medium">
              Sources the draft was written from
            </summary>
            <ul className="mt-3 space-y-1.5">
              {research.sources.map((source) => (
                <li key={source}>
                  <a
                    className="inline-flex items-center gap-1 break-all underline"
                    href={source}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {source} <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                  </a>
                </li>
              ))}
            </ul>
          </details>
        ) : null}

        {canEdit ? (
          <div className="mt-6 flex flex-wrap gap-2">
            <Button
              className="gap-1.5"
              disabled={savingSections || researching || !sectionsDirty}
              onClick={() => void saveSections()}
            >
              {savingSections ? (
                <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
              ) : (
                <Save className="h-4 w-4" aria-hidden="true" />
              )}
              {savingSections ? "Saving" : "Save profile"}
            </Button>
            <Button
              variant="outline"
              disabled={savingSections || researching || !sectionsDirty}
              onClick={() => {
                setSections(saved);
                setResearch(null);
              }}
            >
              Discard changes
            </Button>
          </div>
        ) : null}
      </Section>
    </div>
  );
}
