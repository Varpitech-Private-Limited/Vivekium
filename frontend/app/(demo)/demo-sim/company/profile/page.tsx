"use client";

import * as React from "react";
import { Search } from "lucide-react";

import { DetailItem, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { act, latency } from "@/lib/demo-sim/store";
import type { Company } from "@/lib/demo-sim/types";
import { workspaceFor, type Workspace } from "@/lib/demo-sim/workspace";
import { RecordEditor } from "../../_components/record-editor";
import { CompanyPage, useWorkspace } from "../../_components/workspace";

/** Each is dark enough for white text. */
const COLOURS: Record<string, string> = { Navy: "#1b2b4b", Teal: "#0f6b5c", Plum: "#5b2a5e", Brick: "#8a3324", Slate: "#37474f" };

type Story = Pick<Company, "about" | "culture" | "benefits">;

/** What a role that cannot edit sees in place of an editor. */
function Facts({ title, items }: { title: string; items: [string, string][] }) {
  return (
    <Section title={title}>
      <dl className="grid gap-4 sm:grid-cols-2">
        {items.map(([label, value]) => <DetailItem key={label} label={label}>{value || "Not added"}</DetailItem>)}
      </dl>
    </Section>
  );
}

function Research({ company, onUse }: { company: Company; onUse: (story: Story) => Promise<void> }) {
  const [busy, setBusy] = React.useState(false);
  const [draft, setDraft] = React.useState<Story | null>(null);

  const research = async () => {
    setBusy(true);
    await latency();
    setDraft({
      about: `${company.name} is a fictional company in ${(company.industry || "its field").toLowerCase()}. It serves customers across India and is growing its team.`,
      culture: "People agree a plan in writing, work in small teams and review finished work together every fortnight.",
      benefits: "Family health cover, paid learning days, flexible hours and a yearly wellness day.",
    });
    setBusy(false);
  };

  return (
    <Section
      title="Company research"
      description="Prepares a draft from the company website before editing begins. In this demo the draft is invented and no website is read."
      actions={
        <Button variant="outline" disabled={busy} onClick={() => void research()}>
          <Search aria-hidden="true" /> {busy ? "Researching" : "Research company"}
        </Button>
      }
      contentClassName={draft ? undefined : "hidden"}
    >
      {draft ? (
        <div className="space-y-4">
          <dl className="space-y-4">
            <DetailItem label="About company">{draft.about}</DetailItem>
            <DetailItem label="Work life">{draft.culture}</DetailItem>
            <DetailItem label="Benefits">{draft.benefits}</DetailItem>
          </dl>
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                await onUse(draft);
                setBusy(false);
                setDraft(null);
              }}
            >
              Use this draft
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setDraft(null)}>Discard</Button>
          </div>
        </div>
      ) : null}
    </Section>
  );
}

function Branding({ name, workspace }: { name: string; workspace: Workspace | undefined }) {
  const initials = name.split(" ").slice(0, 2).map((word) => word[0]).join("");
  return (
    <Section title="How your brand looks" description="Your mark, colour and line together.">
      <div
        className="flex items-center gap-4 rounded-lg border border-border p-5 text-white"
        style={{ backgroundColor: COLOURS[workspace?.colour ?? ""] ?? COLOURS.Navy }}
      >
        <span aria-hidden="true" className="grid h-12 w-12 shrink-0 place-items-center rounded-lg border border-white/60 text-subheading font-bold">{initials}</span>
        <p className="min-w-0">
          <span className="block text-subheading font-semibold">{name}</span>
          <span className="block text-sm">{workspace?.tagline || "Add a line that says what you do"}</span>
        </p>
      </div>
    </Section>
  );
}

export default function CompanyProfilePage() {
  const { me, company, workspace, can } = useWorkspace();
  const { toast } = useToast();
  if (!me || !company) return null;
  const canEdit = can("edit_company_profile");
  const story: Story = { about: company.about, culture: company.culture, benefits: company.benefits };

  const save = (facts: Partial<Company>, extra: Partial<Workspace> = {}) =>
    act((draft) => {
      const row = draft.companies.find((item) => item.id === me.companyId);
      if (row) Object.assign(row, facts);
      Object.assign(workspaceFor(draft, me.companyId), extra);
    });

  return (
    <CompanyPage title="Company Profile" needs={["view_company_jobs"]} description={`${company.name}. Candidates read the job description sections beside every job you post.`}>
      <div className="max-w-3xl space-y-6">
        <ReadOnlyNotice canEdit={canEdit} resource="the company profile" />
        {canEdit ? (
          <>
            <RecordEditor
              title="Company details"
              description="The registered name is set when the workspace is created."
              fields={[
                { key: "industry", label: "Industry", required: true },
                { key: "location", label: "Head office", required: true },
                { key: "website", label: "Website", hint: "For example northwind.example" },
                { key: "phone", label: "Phone", type: "tel" },
              ]}
              rows={[{ industry: company.industry, location: company.location, website: workspace?.website ?? "", phone: workspace?.phone ?? "" }]}
              onSave={([{ industry, location, website, phone }]) => save({ industry, location }, { website, phone })}
            />
            <Research
              company={company}
              onUse={async (next) => {
                await save(next);
                toast({ title: "Draft saved to your profile", description: "Edit any section below." });
              }}
            />
            <RecordEditor
              title="Job description sections"
              fields={[
                { key: "about", label: "About company", type: "long", required: true, hint: "What the company does, who it serves, and what stage it is at." },
                { key: "culture", label: "Work life", type: "long", hint: "How people actually work here: hours, location, rhythm, autonomy." },
                { key: "benefits", label: "Benefits", type: "long", hint: "What the company offers beyond salary." },
              ]}
              rows={[story]}
              onSave={([row]) => save(row)}
            />
            <RecordEditor
              title="Branding"
              fields={[
                { key: "tagline", label: "Tagline" },
                { key: "colour", label: "Brand colour", options: Object.keys(COLOURS) },
              ]}
              rows={[{ tagline: workspace?.tagline ?? "", colour: workspace?.colour ?? "Navy" }]}
              onSave={([row]) => save({}, row)}
            />
          </>
        ) : (
          <>
            <Facts
              title="Company details"
              items={[["Industry", company.industry], ["Head office", company.location], ["Website", workspace?.website ?? ""], ["Phone", workspace?.phone ?? ""]]}
            />
            <Facts title="Job description sections" items={[["About company", story.about], ["Work life", story.culture], ["Benefits", story.benefits]]} />
          </>
        )}
        <Branding name={company.name} workspace={workspace} />
      </div>
    </CompanyPage>
  );
}
