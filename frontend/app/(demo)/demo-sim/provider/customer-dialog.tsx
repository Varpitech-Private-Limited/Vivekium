"use client";

import * as React from "react";

import { ComplianceDocumentsSection } from "@/components/compliance-documents-section";
import { ConfirmButton } from "@/components/confirm-button";
import { DetailItem, Section } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { day, moment } from "@/lib/demo-sim/format";
import { editCustomer, inviteOwner, providerName, setArchived, type CustomerRecord } from "@/lib/demo-sim/provider";
import { act, useDemo } from "@/lib/demo-sim/store";
import { EMAIL, SAMPLE_DOCUMENT, adjustReports, documentSlots, transferOwnershipAsProvider } from "@/lib/demo-sim/workspace";
import { COMPANY_ROLE_LABELS } from "@/lib/staff-roles";
import { ChoiceField, RecordEditor } from "../_components/record-editor";
import { useRun } from "../_components/workspace";

function AdjustReports({ customer }: { customer: CustomerRecord }) {
  const { busy, run } = useRun();
  const [change, setChange] = React.useState("");
  const [reason, setReason] = React.useState("");
  const [checked, setChecked] = React.useState(false);
  const amount = Number(change);
  const errors = {
    change: change.trim() && Number.isInteger(amount) && amount !== 0 ? null : "Enter a whole number, such as 5 or -5.",
    reason: reason.trim() ? null : "Enter a reason.",
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (errors.change || errors.reason) return;
    const saved = await run((draft) => adjustReports(draft, customer.id, amount, reason, providerName(draft)), {
      title: "Reports adjusted",
      description: `${customer.name} can see the reason in their statement.`,
    });
    if (!saved) return;
    setChange("");
    setReason("");
    setChecked(false);
  };

  return (
    <Section title="Reports" description={`Available: ${customer.reports}. Reports you add last three months, like bought ones.`}>
      <form onSubmit={save} noValidate className="grid items-start gap-4 sm:grid-cols-[8rem_minmax(0,1fr)]">
        <FormField label="Change" htmlFor="adjust-change" required error={checked ? errors.change : null} hint="Such as 5 or -5">
          <Input id="adjust-change" value={change} onChange={(event) => setChange(event.target.value)} />
        </FormField>
        <FormField label="Reason" htmlFor="adjust-reason" required error={checked ? errors.reason : null} hint="The customer sees this">
          <Input id="adjust-reason" value={reason} onChange={(event) => setReason(event.target.value)} />
        </FormField>
        <div className="sm:col-span-2">
          <Button type="submit" variant="outline" disabled={busy}>{busy ? "Saving" : "Adjust reports"}</Button>
        </div>
      </form>
    </Section>
  );
}

/** A customer signed by Business Development has nobody in it until this is done. */
function InviteOwner({ customer }: { customer: CustomerRecord }) {
  const { busy, run } = useRun();
  const waiting = customer.team.find((member) => member.role === "client");
  const [name, setName] = React.useState(waiting?.name ?? customer.contact);
  const [email, setEmail] = React.useState(waiting?.email ?? customer.email);
  const [checked, setChecked] = React.useState(false);
  const errors = { name: name.trim() ? null : "Enter a name.", email: EMAIL.test(email.trim()) ? null : "Enter a valid email address." };
  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (errors.name || errors.email) return;
    await run((draft) => inviteOwner(draft, customer.id, { name, email }), { title: "Invitation sent", description: "Open it under Every email, from the demo's front page, to join as the owner." });
  };
  return (
    <form onSubmit={send} noValidate className="mt-5 grid items-start gap-4 border-t border-border pt-5 sm:grid-cols-2">
      {waiting ? <p className="text-sm sm:col-span-2">{waiting.name} has been invited as the Company Owner and has not joined yet.</p> : (
        <>
          <FormField label="Owner's name" htmlFor="owner-name" required error={checked ? errors.name : null}>
            <Input id="owner-name" value={name} onChange={(event) => setName(event.target.value)} />
          </FormField>
          <FormField label="Owner's email" htmlFor="owner-email" required error={checked ? errors.email : null}>
            <Input id="owner-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
          </FormField>
        </>
      )}
      <div className="sm:col-span-2"><Button type="submit" variant="outline" disabled={busy}>{busy ? "Sending" : waiting ? "Send the invitation again" : "Invite the Company Owner"}</Button></div>
    </form>
  );
}

function Team({ customer }: { customer: CustomerRecord }) {
  const { busy, run } = useRun();
  const [chosen, setChosen] = React.useState("");
  const eligible = customer.team.filter((member) => member.status === "active" && member.role !== "client");
  const next = eligible.find((member) => member.name === chosen);

  const transfer = async () => {
    if (!next) return;
    await run((draft) => transferOwnershipAsProvider(draft, next.id, providerName(draft)), { title: `${next.name} is now the Company Owner` });
    setChosen("");
  };

  return (
    <Section title={`Team (${customer.team.length})`} description="The customer looks after their own team. Move ownership only when they ask.">
      {customer.team.length === 0 ? <p className="text-sm">Nobody has joined this workspace yet.</p> : null}
      <ul className="divide-y divide-border">
        {customer.team.map((member) => (
          <li key={member.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
            <span className="min-w-0">
              <span className="block font-semibold">{member.name}</span>
              <span className="break-all">{member.email}</span>
            </span>
            <span className="flex flex-wrap gap-2">
              <Badge variant="outline">{COMPANY_ROLE_LABELS[member.role]}</Badge>
              {member.status === "active" ? null : <Badge variant="outline">{member.status === "invited" ? "Invited" : "Deactivated"}</Badge>}
            </span>
          </li>
        ))}
      </ul>
      {customer.team.some((member) => member.role === "client" && member.status !== "invited") ? null : <InviteOwner customer={customer} />}
      {customer.team.length === 0 ? null : eligible.length === 0 ? (
        <p className="mt-4 text-sm">Ownership can be transferred once another person in this company has an active account.</p>
      ) : (
        <div className="mt-5 flex flex-wrap items-end gap-3 border-t border-border pt-5">
          <FormField label="New Company Owner" htmlFor="transfer-owner" className="min-w-0 flex-1 basis-56">
            <ChoiceField id="transfer-owner" value={next?.name ?? ""} options={eligible.map((member) => member.name)} onChange={setChosen} />
          </FormField>
          <ConfirmButton
            variant="outline"
            disabled={busy || !next}
            title={`Make ${next?.name} the Company Owner?`}
            description={`${customer.contact} becomes a Company Admin in the same step. A company always has exactly one owner.`}
            confirmLabel="Transfer ownership"
            onConfirm={() => void transfer()}
          >
            Transfer ownership
          </ConfirmButton>
        </div>
      )}
    </Section>
  );
}

export function CustomerDialog({ customer, onClose }: { customer: CustomerRecord; onClose: () => void }) {
  const state = useDemo();
  const { busy, run } = useRun();
  const { workspace } = customer;
  const archived = Boolean(workspace?.archivedAt);
  const activity = state.audit.filter((entry) => entry.companyId === customer.id).slice(0, 20);
  const jobs = (status: string) => customer.jobs.filter((job) => job.status === status).length;
  const since = workspace?.createdAt ?? customer.signedAt;

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{customer.name}</DialogTitle>
          <DialogDescription>
            Everything held for this sample customer. {archived ? "Archived: hidden from the active list, with nothing deleted." : "Active."}
          </DialogDescription>
        </DialogHeader>
        <div className="min-w-0 space-y-6">
          <RecordEditor
            title="Customer details"
            fields={[
              { key: "industry", label: "Industry", required: true },
              { key: "website", label: "Website" },
              { key: "notes", label: "Notes", type: "long", hint: "Only the Provider sees these." },
            ]}
            rows={[{ industry: customer.industry, website: workspace?.website ?? "", notes: workspace?.notes ?? "" }]}
            onSave={([row]) => act((draft) => editCustomer(draft, customer.id, row))}
          />
          <Section title="At a glance">
            <dl className="grid gap-4 sm:grid-cols-2">
              <DetailItem label="Primary contact">{customer.contact}, {customer.email}</DetailItem>
              <DetailItem label="Customer since">{since ? day(since) : "Not recorded"}</DetailItem>
              <DetailItem label="Jobs">{jobs("Open")} open, {jobs("Draft")} draft, {jobs("Closed")} closed</DetailItem>
              <DetailItem label="Candidates who applied">{customer.candidates}</DetailItem>
            </dl>
          </Section>
          <AdjustReports customer={customer} />
          <Team customer={customer} />
          <Section title="Compliance documents">
            <ComplianceDocumentsSection slots={documentSlots(workspace)} documentHref={() => SAMPLE_DOCUMENT} />
          </Section>
          <Section title="Activity" description="Newest first, up to the last twenty changes.">
            {activity.length === 0 ? <p className="text-sm">Nothing recorded yet.</p> : null}
            <ol className="divide-y divide-border">
              {activity.map((entry) => (
                <li key={entry.id} className="py-2.5 text-sm">
                  <p className="break-words"><span className="font-semibold">{entry.target}</span>: {entry.summary}</p>
                  <p className="text-xs">By {entry.actor}, {moment(entry.at)}</p>
                </li>
              ))}
            </ol>
          </Section>
        </div>
        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={onClose}>Close customer</Button>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => void run((draft) => setArchived(draft, customer.id, !archived), { title: archived ? "Customer restored" : "Customer archived" })}
          >
            {archived ? "Restore customer" : "Archive customer"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
