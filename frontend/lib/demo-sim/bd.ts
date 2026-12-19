// What the simulated Business Development portal does with a lead.
import type { BDJobCard, BDLead, BDLeadFormValues, BDSocialSource } from "@/lib/bd-types";
import { sendEmail } from "./actions";
import { newProgress } from "./seed";
import { newId } from "./store";
import type { DemoState } from "./types";

const now = () => new Date().toISOString();
const orNull = (value: string) => value.trim() || null;

function fields(values: BDLeadFormValues) {
  const source = values.social_source && values.social_source !== "direct" ? (values.social_source as BDSocialSource) : null;
  return {
    company_name: values.company_name.trim(),
    website: orNull(values.website),
    industry: orNull(values.industry),
    location: orNull(values.location),
    contact_name: orNull(values.contact_name),
    contact_email: orNull(values.contact_email),
    contact_phone: orNull(values.contact_phone),
    notes: orNull(values.notes),
    social_source: source,
    channel: source ? ("social" as const) : ("personal" as const),
  };
}

const bdName = (draft: DemoState) => draft.personas.find((p) => p.id === draft.session.bd)?.name ?? null;

export function addLead(draft: DemoState, values: BDLeadFormValues): void {
  draft.leads.unshift({
    ...fields(values),
    id: newId("lead"),
    progress: newProgress(),
    agreement: null,
    agreement_at: null,
    tenant_id: null,
    owner_user_id: draft.session.bd,
    owner_name: bdName(draft),
    archived_at: null,
    created_at: now(),
    updated_at: now(),
  });
}

/** Change one lead. Every change stamps `updated_at`. */
export function editLead(draft: DemoState, id: string, change: (lead: BDLead) => void): void {
  const lead = draft.leads.find((item) => item.id === id);
  if (!lead) return;
  change(lead);
  lead.updated_at = now();
}

export const saveLead = (draft: DemoState, id: string, values: BDLeadFormValues) =>
  editLead(draft, id, (lead) => Object.assign(lead, fields(values)));

export const markProgress = (draft: DemoState, id: string, key: string, done: boolean) =>
  editLead(draft, id, (lead) => {
    const step = lead.progress.find((item) => item.key === key);
    if (!step) return;
    step.done = done;
    // The first date is kept when a box is cleared, as in the product.
    if (done) step.at ??= now();
  });

/** Signed makes the lead a customer; anything else takes it off that list. */
export const setAgreement = (draft: DemoState, id: string, agreement: boolean | null) =>
  editLead(draft, id, (lead) => {
    lead.agreement = agreement;
    lead.agreement_at = agreement ? now() : null;
    lead.tenant_id = agreement ? `tenant-${id}` : null;
  });

export const customers = (state: DemoState) => state.leads.filter((lead) => lead.agreement === true && !lead.archived_at);

/** Write to a lead: the email lands in the outbox and counts as an interaction. */
export function sendOutreach(draft: DemoState, leadId: string, subject: string, body: string): void {
  const lead = draft.leads.find((item) => item.id === leadId);
  if (!lead?.contact_email) return;
  sendEmail(draft, {
    to: lead.contact_email,
    toName: lead.contact_name ?? lead.company_name,
    from: bdName(draft) ?? "Vivekium",
    template: "outreach",
    data: { subject, body },
  });
  const step = lead.progress.slice(0, 3).find((item) => !item.done);
  if (step) markProgress(draft, leadId, step.key, true);
}

const FOUND = [
  ["Amber Example Works", "Highly Matching", "Head of Talent"],
  ["Cobalt Sample Group", "Matching", "HR Director"],
  ["Juniper Example Partners", "Matching", null],
  ["Monsoon Sample Ventures", "Partly Matching", "Recruitment Lead"],
] as const;

/** Invented companies shaped by the search. Nothing is looked up. */
export function simulatedSearch(query: { role: string; city: string; industry: string; company: string }): BDJobCard[] {
  const all = FOUND.map(([company, confidence_label, contact_role], index) => {
    const slug = company.toLowerCase().replace(/ (example|sample) /, "-");
    return {
      job_title: index === 3 ? `Associate ${query.role}` : query.role,
      company,
      city: query.city,
      industry: query.industry,
      company_url: `${slug}.example`,
      job_url: null,
      source_domain: `${slug}.example`,
      contact_name: null,
      contact_role,
      contact_email: contact_role ? `careers@${slug}.example` : null,
      contact_phone: null,
      contact_source_url: null,
      confidence_label,
    };
  });
  const wanted = query.company.trim().toLowerCase();
  return wanted ? all.filter((card) => card.company.toLowerCase().includes(wanted)) : all;
}
