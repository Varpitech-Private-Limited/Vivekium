"use client";

import * as React from "react";
import { Archive, Mail, Pencil, Plus, Search } from "lucide-react";

import { AgreementCell, ProgressCheckbox, SourceBadge, type AgreementChoice } from "@/components/bd/lead-cells";
import { LeadFormModal } from "@/components/bd/lead-form-modal";
import { ExportXlsxButton } from "@/components/export-xlsx-button";
import { EmptyState } from "@/components/page-primitives";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { PROGRESS_SHORT_LABELS, SOCIAL_SOURCES, SOCIAL_SOURCE_LABELS, type BDLead, type BDProgressFlag } from "@/lib/bd-types";
import { addLead, editLead, markProgress, saveLead, sendOutreach, setAgreement } from "@/lib/demo-sim/bd";
import { act, update, useDemo } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import { DemoPage } from "../_components/demo-shell";

const AGREEMENTS = { all: "All agreements", signed: "Signed", declined: "Declined", undecided: "Not decided" };
const agreementOf = (lead: BDLead) => (lead.agreement === null ? "undecided" : lead.agreement ? "signed" : "declined");
const about = (lead: BDLead) => [lead.industry, lead.location].filter(Boolean).join(", ") || lead.website || "No details yet";

type Ask = { title: string; body: string; action: string; run: (draft: DemoState) => void; done: string };

export default function ReachPage() {
  const { leads } = useDemo();
  const { toast } = useToast();
  const [query, setQuery] = React.useState("");
  const [source, setSource] = React.useState("all");
  const [agreement, setAgreementFilter] = React.useState("all");
  const [archived, setArchived] = React.useState(false);
  const [form, setForm] = React.useState<BDLead | "new" | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [writing, setWriting] = React.useState<BDLead | null>(null);
  const [ask, setAsk] = React.useState<Ask | null>(null);

  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = leads.filter((lead) => {
    const text = [lead.company_name, lead.industry, lead.location, lead.contact_name].join(" ").toLowerCase();
    return (
      Boolean(lead.archived_at) === archived &&
      (source === "all" || (lead.social_source ?? "direct") === source) &&
      (agreement === "all" || agreementOf(lead) === agreement) &&
      words.every((word) => text.includes(word))
    );
  });

  const choose = (lead: BDLead, choice: AgreementChoice) => {
    if (choice === lead.agreement) return;
    const run = (draft: DemoState) => setAgreement(draft, lead.id, choice);
    if (choice === true) {
      setAsk({ title: `Mark ${lead.company_name} as signed?`, body: "This creates a customer, and the company appears on the Customers page.", action: "Mark as signed", done: "Customer created", run });
    } else if (lead.agreement === true) {
      setAsk({ title: `Take back the agreement with ${lead.company_name}?`, body: "The company leaves the Customers page. The history of this lead is kept.", action: "Take it back", done: "Agreement updated", run });
    } else {
      void act(run);
    }
  };

  const actions = (lead: BDLead) => (
    <div className="flex flex-wrap gap-2">
      <Button variant="outline" size="sm" disabled={!lead.contact_email} aria-label={`Write to ${lead.company_name}`} onClick={() => setWriting(lead)}>
        <Mail aria-hidden="true" /> Write
      </Button>
      <Button variant="outline" size="sm" aria-label={`Edit ${lead.company_name}`} onClick={() => setForm(lead)}>
        <Pencil aria-hidden="true" /> Edit
      </Button>
      <Button
        variant="outline"
        size="sm"
        aria-label={`${lead.archived_at ? "Restore" : "Archive"} ${lead.company_name}`}
        onClick={() =>
          lead.archived_at
            ? void act((draft) => editLead(draft, lead.id, (row) => void (row.archived_at = null))).then(() => toast({ title: "Lead restored" }))
            : setAsk({
                title: `Archive ${lead.company_name}?`,
                body: "The lead is hidden from this list, not deleted. Show archived brings it back.",
                action: "Archive lead",
                done: "Lead archived",
                run: (draft) => editLead(draft, lead.id, (row) => void (row.archived_at = new Date().toISOString())),
              })
        }
      >
        <Archive aria-hidden="true" /> {lead.archived_at ? "Restore" : "Archive"}
      </Button>
    </div>
  );

  const agreementCell = (lead: BDLead) => (
    <AgreementCell agreement={lead.agreement} agreementAt={lead.agreement_at} leadName={lead.company_name} onChoose={(choice) => choose(lead, choice)} />
  );
  const tick = (lead: BDLead, key: string) => (done: boolean) => update((draft) => markProgress(draft, lead.id, key, done));

  return (
    <DemoPage
      title="BD Reach"
      description="Every company the team is working, however it was found, and how far each one has got."
      actions={
        <>
          <ExportXlsxButton
            fileName="demo-bd-reach"
            rows={shown.map((lead) => ({
              company: lead.company_name,
              industry: lead.industry ?? "",
              location: lead.location ?? "",
              contact: lead.contact_name ?? "",
              email: lead.contact_email ?? "",
              agreement: AGREEMENTS[agreementOf(lead)],
            }))}
          />
          <Button onClick={() => setForm("new")}><Plus aria-hidden="true" /> Add lead</Button>
        </>
      }
    >
      <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-center">
        <div className="relative lg:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
          <Input type="search" value={query} onChange={(event) => setQuery(event.target.value)} className="pl-9" placeholder="Company, industry, location or contact" aria-label="Search leads" />
        </div>
        <Select value={source} onValueChange={setSource}>
          <SelectTrigger className="lg:w-48" aria-label="Filter by source"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All sources</SelectItem>
            <SelectItem value="direct">Approached directly</SelectItem>
            {SOCIAL_SOURCES.map((item) => <SelectItem key={item} value={item}>{SOCIAL_SOURCE_LABELS[item]}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={agreement} onValueChange={setAgreementFilter}>
          <SelectTrigger className="lg:w-44" aria-label="Filter by agreement"><SelectValue /></SelectTrigger>
          <SelectContent>
            {Object.entries(AGREEMENTS).map(([value, label]) => <SelectItem key={value} value={value}>{label}</SelectItem>)}
          </SelectContent>
        </Select>
        <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm">
          <input type="checkbox" className="h-4 w-4" checked={archived} onChange={(event) => setArchived(event.target.checked)} /> Show archived
        </label>
        <p className="text-sm tabular-nums lg:ml-auto" role="status">{shown.length} lead{shown.length === 1 ? "" : "s"}</p>
      </div>

      {shown.length === 0 ? (
        <EmptyState title={archived ? "No archived leads" : leads.length ? "No leads match this search" : "No leads yet"} description="Change the filters, or add the next company the team is working." />
      ) : (
        <>
          <div className="hidden overflow-x-auto rounded-md border border-border xl:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Company</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>Primary contact</TableHead>
                  {shown[0].progress.map((step) => <TableHead key={step.key} className="text-center">{PROGRESS_SHORT_LABELS[step.key as BDProgressFlag]}</TableHead>)}
                  <TableHead>Agreement</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {shown.map((lead) => (
                  <TableRow key={lead.id}>
                    <TableCell><span className="block font-medium">{lead.company_name}</span><span className="block text-xs">{about(lead)}</span></TableCell>
                    <TableCell><SourceBadge source={lead.social_source} /></TableCell>
                    <TableCell><span className="block">{lead.contact_name ?? "No contact name"}</span><span className="block text-xs">{lead.contact_email ?? "No email"}</span></TableCell>
                    {lead.progress.map((step) => (
                      <TableCell key={step.key} className="text-center"><ProgressCheckbox step={step} leadName={lead.company_name} onToggle={tick(lead, step.key)} /></TableCell>
                    ))}
                    <TableCell>{agreementCell(lead)}</TableCell>
                    <TableCell>{actions(lead)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <ul className="grid gap-4 md:grid-cols-2 xl:hidden">
            {shown.map((lead) => (
              <li key={lead.id} className="space-y-4 rounded-xl border border-border bg-surface p-5">
                <div className="flex items-start justify-between gap-3">
                  <div><h2 className="font-semibold">{lead.company_name}</h2><p className="text-xs">{about(lead)}</p></div>
                  <SourceBadge source={lead.social_source} />
                </div>
                <p className="text-sm">{lead.contact_name ?? "No contact name"}<span className="block break-all text-xs">{lead.contact_email ?? "No email"}</span></p>
                <div className="space-y-2">
                  {lead.progress.map((step) => <ProgressCheckbox key={step.key} step={step} leadName={lead.company_name} showCaption onToggle={tick(lead, step.key)} />)}
                </div>
                <div><p className="mb-1.5 text-xs font-medium">Agreement</p>{agreementCell(lead)}</div>
                {actions(lead)}
              </li>
            ))}
          </ul>
        </>
      )}

      {form ? (
        <LeadFormModal
          lead={form === "new" ? null : form}
          saving={saving}
          onCancel={() => setForm(null)}
          onSave={(values) => {
            setSaving(true);
            void act((draft) => (form === "new" ? addLead(draft, values) : saveLead(draft, form.id, values))).then(() => {
              setSaving(false);
              setForm(null);
              toast({ title: form === "new" ? "Lead added" : "Lead saved" });
            });
          }}
        />
      ) : null}
      {writing ? <OutreachDialog lead={writing} onClose={() => setWriting(null)} /> : null}
      <AlertDialog open={ask !== null} onOpenChange={(open) => !open && setAsk(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{ask?.title}</AlertDialogTitle>
            <AlertDialogDescription>{ask?.body}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={() => { if (ask) void act(ask.run).then(() => toast({ title: ask.done })); }}>{ask?.action}</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </DemoPage>
  );
}

function OutreachDialog({ lead, onClose }: { lead: BDLead; onClose: () => void }) {
  const { toast } = useToast();
  const [subject, setSubject] = React.useState(`Hiring at ${lead.company_name}`);
  const [body, setBody] = React.useState(
    `I noticed ${lead.company_name} is growing its team. Vivekium reads each candidate against what the business needs and gives your hiring team an analysis in words.\n\nWould a short walk-through next week be useful?`,
  );
  const [checked, setChecked] = React.useState(false);
  const [busy, setBusy] = React.useState(false);

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!subject.trim() || !body.trim()) return;
    setBusy(true);
    await act((draft) => sendOutreach(draft, lead.id, subject.trim(), body.trim()));
    toast({ title: "Added to the outbox", description: "Nothing was really sent." });
    onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[88vh] max-w-xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Write to {lead.contact_name ?? lead.company_name}</DialogTitle>
          <DialogDescription>To {lead.contact_email}. This goes to the simulated outbox only.</DialogDescription>
        </DialogHeader>
        <form onSubmit={send} noValidate className="space-y-4">
          <FormField label="Subject" htmlFor="outreach-subject" required error={checked && !subject.trim() ? "Enter a subject." : null}>
            <Input id="outreach-subject" value={subject} maxLength={200} onChange={(event) => setSubject(event.target.value)} />
          </FormField>
          <FormField label="Message" htmlFor="outreach-body" required error={checked && !body.trim() ? "Write a message." : null}>
            <Textarea id="outreach-body" rows={8} value={body} maxLength={4000} onChange={(event) => setBody(event.target.value)} />
          </FormField>
          <Button type="submit" disabled={busy}>{busy ? "Sending" : "Send"}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
