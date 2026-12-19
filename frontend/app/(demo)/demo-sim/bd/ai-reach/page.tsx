"use client";

import * as React from "react";
import { Globe, Search, Users, type LucideIcon } from "lucide-react";

import { VivekiumAiMark } from "@/components/brand";
import { EmptyState, LoadingCards } from "@/components/page-primitives";
import { Badge, ratingVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import type { BDJobCard } from "@/lib/bd-types";
import { addLead, customers, simulatedSearch } from "@/lib/demo-sim/bd";
import { act, latency, useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";

const FIELDS = [
  { key: "role", label: "Job role", example: "Senior Backend Engineer", missing: "Enter a job role." },
  { key: "city", label: "City", example: "Bengaluru", missing: "Enter a city." },
  { key: "industry", label: "Industry", example: "Financial services", missing: "Enter an industry." },
  { key: "company", label: "Company", example: "", missing: null },
] as const;
type Query = Record<(typeof FIELDS)[number]["key"], string>;

export default function AIReachPage() {
  const state = useDemo();
  const [query, setQuery] = React.useState<Query>({ role: "", city: "", industry: "", company: "" });
  const [checked, setChecked] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const [found, setFound] = React.useState<{ similar: BDJobCard[]; web: BDJobCard[] } | null>(null);

  const error = (field: (typeof FIELDS)[number]) => (checked && field.missing && query[field.key].trim().length < 2 ? field.missing : null);

  const search = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (FIELDS.some((field) => field.missing && query[field.key].trim().length < 2)) return;
    setBusy(true);
    await latency();
    await latency();
    const industry = query.industry.trim().toLowerCase();
    const web = simulatedSearch(query);
    const similar = customers(state)
      .filter((lead) => lead.industry?.toLowerCase().includes(industry) || industry.includes(lead.industry?.toLowerCase() ?? "?"))
      .map((lead): BDJobCard => ({
        job_title: query.role,
        company: lead.company_name,
        city: lead.location,
        industry: lead.industry,
        company_url: lead.website ?? "",
        job_url: null,
        source_domain: lead.website,
        contact_name: lead.contact_name,
        contact_role: null,
        contact_email: lead.contact_email,
        contact_phone: null,
        contact_source_url: null,
        confidence_label: "Highly Matching",
      }));
    setFound({ similar, web });
    setBusy(false);
  };

  return (
    <DemoPage title="AI Reach" description="Find companies that are hiring. In this demo the results are invented from your search.">
      <form onSubmit={search} noValidate className="rounded-xl border border-border bg-surface p-5">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {FIELDS.map((field) => (
            <FormField key={field.key} label={field.label} htmlFor={`ai-${field.key}`} required={Boolean(field.missing)} error={error(field)} hint={field.missing ? undefined : "Optional"}>
              <Input id={`ai-${field.key}`} value={query[field.key]} maxLength={160} placeholder={field.example} onChange={(event) => setQuery({ ...query, [field.key]: event.target.value })} />
            </FormField>
          ))}
        </div>
        <Button type="submit" className="mt-5" disabled={busy}>
          {busy ? <><VivekiumAiMark size={16} thinking /> Searching</> : <><Search aria-hidden="true" /> Search</>}
        </Button>
      </form>

      <div className="mt-8 space-y-10" aria-live="polite">
        {busy ? (
          <LoadingCards label="Searching" />
        ) : found ? (
          <>
            <Segment title="Similar to our customers" hint="Matched against the sample customers in this demo." icon={Users} cards={found.similar} empty="No sample customer works in this industry. Try Financial services or Construction." />
            <Segment title="From the internet, simulated" hint="Invented companies. The demo never looks anything up." icon={Globe} cards={found.web} empty="No invented company has that name. Leave Company empty to see them all." />
          </>
        ) : (
          <EmptyState icon={Search} title="Search to see who is hiring" description="Enter a job role, a city and an industry." />
        )}
      </div>
    </DemoPage>
  );
}

function Segment({ title, hint, icon: Icon, cards, empty }: { title: string; hint: string; icon: LucideIcon; cards: BDJobCard[]; empty: string }) {
  const { leads } = useDemo();
  const { toast } = useToast();
  const add = (card: BDJobCard) =>
    act((draft) =>
      addLead(draft, {
        company_name: card.company,
        website: card.company_url,
        industry: card.industry ?? "",
        location: card.city ?? "",
        contact_name: card.contact_name ?? card.contact_role ?? "",
        contact_email: card.contact_email ?? "",
        contact_phone: "",
        notes: `Found hiring for ${card.job_title}.`,
        social_source: "direct",
      }),
    ).then(() => toast({ title: "Lead added", description: `${card.company} is on BD Reach.` }));

  return (
    <section aria-label={title}>
      <h2 className="flex items-center gap-2 text-heading font-semibold"><Icon className="h-5 w-5" aria-hidden="true" /> {title}</h2>
      <p className="mb-4 mt-1 text-sm">{hint}</p>
      {cards.length === 0 ? (
        <EmptyState icon={Icon} title="Nothing found" description={empty} />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {cards.map((card) => {
            const known = leads.some((lead) => lead.company_name === card.company);
            return (
              <li key={card.company} className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-5 text-sm">
                <div className="flex items-start justify-between gap-3">
                  <h3 className="font-semibold">{card.job_title}</h3>
                  <Badge variant={ratingVariant(card.confidence_label)} className="shrink-0">{card.confidence_label}</Badge>
                </div>
                <p>{[card.company, card.city, card.industry].filter(Boolean).join(", ")}</p>
                <p className="break-all">
                  {card.contact_email ? `${card.contact_name ?? card.contact_role}: ${card.contact_email}` : "No contact is published. Start from the company site."}
                  <span className="block text-xs">{card.company_url}</span>
                </p>
                <Button size="sm" variant="outline" className="mt-auto self-start" disabled={known} aria-label={`Add ${card.company} as a lead`} onClick={() => void add(card)}>
                  {known ? "Already on BD Reach" : "Add as lead"}
                </Button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
