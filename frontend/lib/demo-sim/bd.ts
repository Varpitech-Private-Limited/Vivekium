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

/* More sample leads, so every stage, source and filter on BD Reach has rows. */

type SampleLead = [
  id: string,
  company: string,
  industry: string,
  location: string,
  contact: string,
  source: BDSocialSource | null,
  done: number,
  agreement: boolean | null,
  age: number,
  owner: [id: string, name: string] | null,
  extra?: { notes?: string; archivedDaysAgo?: number },
];

const ISHAAN: [string, string] = ["p-bd", "Ishaan Sample"];
const MEHER: [string, string] = ["bd-meher", "Meher Sample"];

const MORE_LEADS: SampleLead[] = [
  ["lead-7", "Cedar Sample Logistics", "Logistics", "Chennai", "Ravi Sample", "linkedin", 3, null, 21, MEHER, { notes: "Hiring twelve warehouse supervisors before March." }],
  ["lead-8", "Indigo Example Software", "Software", "Bengaluru", "Farhan Sample", "x", 2, null, 19, ISHAAN, { notes: "Asked for a demo after their hiring freeze ends." }],
  ["lead-9", "Peacock Sample Hotels", "Hospitality", "Goa", "Zara Sample", "facebook", 1, null, 17, MEHER],
  ["lead-10", "Granite Example Works", "Manufacturing", "Ahmedabad", "Rohan Sample", null, 6, true, 40, ISHAAN, { notes: "Signed after the second plant visit." }],
  ["lead-11", "Orchid Sample Clinics", "Healthcare", "Kochi", "Tara Sample", "instagram", 5, true, 33, MEHER],
  ["lead-12", "Harbour Example Freight", "Logistics", "Visakhapatnam", "Kabir Sample", "google", 3, false, 30, ISHAAN, { notes: "Chose to keep hiring through an agency this year." }],
  ["lead-13", "Willow Sample Schools", "Education", "Lucknow", "Anita Sample", null, 0, null, 3, null],
  ["lead-14", "Coral Example Media", "Media", "Mumbai", "Sahil Sample", "linkedin", 2, null, 28, ISHAAN, { archivedDaysAgo: 5, notes: "Closed their Indian office." }],
  ["lead-15", "Neem Sample Agritech", "Agriculture", "Indore", "Kavya Sample", "linkedin", 4, null, 12, MEHER],
  ["lead-16", "Slate Example Analytics", "Software", "Gurugram", "Arnav Sample", "google", 6, null, 15, ISHAAN, { notes: "Every meeting done. Waiting on their finance team." }],
  ["lead-17", "Mango Sample Exports", "Trade", "Surat", "Isha Sample", "facebook", 1, false, 26, MEHER],
  ["lead-18", "Pearl Example Finance", "Financial services", "Chennai", "Nikhil Sample", "x", 0, null, 1, ISHAAN],
];

/** Adds the extra sample leads that are not on the board yet. */
export function addBDSamples(draft: DemoState, now: Date = new Date()): void {
  const daysAgo = (days: number) => new Date(now.getTime() - days * 86_400_000).toISOString();
  for (const [id, company, industry, location, contact, source, done, agreement, age, owner, extra] of MORE_LEADS) {
    if (draft.leads.some((lead) => lead.id === id)) continue;
    const slug = company.toLowerCase().replace(/ (example|sample) /, "-");
    draft.leads.push({
      id,
      channel: source ? "social" : "personal",
      company_name: company,
      website: `${slug}.example`,
      industry,
      location,
      contact_name: contact,
      contact_email: `${contact.toLowerCase().replace(/ /g, ".")}@${slug}.example`,
      contact_phone: "+91 90000 00000",
      social_source: source,
      progress: newProgress().map((step, i) => ({ ...step, done: i < done, at: i < done ? daysAgo(Math.max(age - 2 - i * 3, 0)) : null })),
      agreement,
      agreement_at: agreement === null ? null : daysAgo(Math.max(age - 20, 1)),
      tenant_id: agreement ? `tenant-${id}` : null,
      owner_user_id: owner?.[0] ?? null,
      owner_name: owner?.[1] ?? null,
      notes: extra?.notes ?? null,
      archived_at: extra?.archivedDaysAgo ? daysAgo(extra.archivedDaysAgo) : null,
      created_at: daysAgo(age),
      updated_at: daysAgo(Math.max(age - 3, 0)),
    });
  }
}
