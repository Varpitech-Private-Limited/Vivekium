"use client";

// The job's requisition: what was approved, where each position stands, and
// what changed since. HR edits it here; the server decides who that is.

import * as React from "react";

import { InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { apiGet, apiPost, apiPut } from "@/lib/api";
import { formatDate } from "@/lib/intelligence";
import { said } from "@/lib/intelligence-api";
import { allRequisitionFields, type PositionSlot, type RequisitionView } from "@/lib/requisition";
import { formErrors, formPayload, formValues, isShown, type FormFieldSpec, type FormValues } from "@/lib/schema-form";
import { ReasonDialog } from "./reason-dialog";
import { RequisitionFields } from "./requisition-fields";
import { focusFirstError } from "./schema-fields";
import { useLoaded, useSubmit } from "./use-submit";

/** Only a job approved before Vivekium recorded approvals has this typed in. */
const APPROVAL_DATE: FormFieldSpec = {
  key: "approval_date",
  label: "Approval date",
  type: "date",
  hint: "Only for a job that was approved outside Vivekium.",
};
const SLOT_LABEL = { open: "Open", filled: "Filled", cancelled: "Cancelled", closed: "Closed unfilled" } as const;

function EditForm({ view, jobId, onSaved, onCancel }: { view: RequisitionView; jobId: string; onSaved: (next: RequisitionView) => void; onCancel: () => void }) {
  const [fields] = React.useState(() => [...allRequisitionFields(view), ...(view.can_enter_approval_date ? [APPROVAL_DATE] : [])]);
  const [initial] = React.useState<FormValues>(() => formValues(fields, view.requisition));
  // A job with nothing stated yet starts from the usual answers.
  const [values, setValues] = React.useState<FormValues>(() => (view.requisition.positions ? initial : { ...initial, positions: "1", priority: initial.priority || "Medium", demand_type: initial.demand_type || "new" }));
  const [reason, setReason] = React.useState("");
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const { busy, submit } = useSubmit();
  const { toast } = useToast();
  const changed = fields.some((field) => String(values[field.key] ?? "") !== String(initial[field.key] ?? ""));
  const approved = Boolean(view.approved_at);
  const reasonNeeded = approved && initial.positions !== "" && values.positions !== initial.positions;

  return (
    <form
      noValidate
      aria-label="Edit the requisition"
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault();
        const found = formErrors(fields, values);
        if (reasonNeeded && !reason.trim()) found.change_reason = "Say why the number of positions changed after approval.";
        setErrors(found);
        if (Object.keys(found).length) {
          // After the render, so a field inside the folded costs can take focus.
          window.setTimeout(() => {
            if (Object.keys(found).some((key) => key !== "change_reason")) focusFirstError("requisition", fields, found);
            else document.getElementById("requisition-change_reason")?.focus();
          });
          return;
        }
        void submit("The requisition was not saved", async () => {
          const next = await said(
            apiPut<RequisitionView>(`/intelligence/jobs/${jobId}/requisition`, { ...formPayload(fields, values), change_reason: reason.trim() || null }),
          );
          toast({ title: "Requisition saved" });
          onSaved(next);
        });
      }}
    >
      <RequisitionFields fields={fields} values={values} errors={errors} onChange={(key, value) => setValues((current) => ({ ...current, [key]: value }))} />
      {approved && changed ? (
        <FormField
          label="Reason for the change"
          htmlFor="requisition-change_reason"
          required={reasonNeeded}
          error={errors.change_reason}
          hint="This requisition is approved. The change and the reason are kept in its history."
        >
          <Textarea id="requisition-change_reason" rows={3} value={reason} onChange={(event) => setReason(event.target.value)} />
        </FormField>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy || !changed}>{busy ? "Saving" : "Save requisition"}</Button>
        <Button type="button" variant="outline" onClick={onCancel} disabled={busy}>Cancel</Button>
      </div>
    </form>
  );
}

function shown(field: FormFieldSpec, stored: Record<string, unknown>, currency: string): string {
  const value = stored[field.key];
  if (field.type === "boolean" && typeof value === "boolean") return value ? "Yes" : "No";
  if (value === null || value === undefined || value === "" || (Array.isArray(value) && !value.length)) return "Not set";
  const label = (one: unknown) => field.options?.find((option) => option.value === String(one))?.label ?? String(one);
  if (Array.isArray(value)) return value.map(label).join(", ");
  if (field.type === "date") return formatDate(String(value)) ?? "Not set";
  if (field.type === "money") return `${currency} ${Number(value).toLocaleString("en-IN")}`;
  return label(value);
}

function Slots({ jobId, slots, canEdit, onChanged }: { jobId: string; slots: PositionSlot[]; canEdit: boolean; onChanged: () => void }) {
  const [acting, setActing] = React.useState<{ slot: PositionSlot; act: "cancel" | "close" } | null>(null);
  const { toast } = useToast();
  if (!slots.length) return null;
  const count = (status: PositionSlot["status"]) => slots.filter((slot) => slot.status === status).length;
  return (
    <section aria-label="Positions" className="space-y-2">
      <h3 className="text-subheading font-semibold">Positions</h3>
      <p className="text-sm">
        {slots.length} approved, {count("filled")} filled, {count("open")} open, {count("cancelled") + count("closed")} cancelled or closed.
      </p>
      <ul className="divide-y divide-border border-y border-border text-sm">
        {slots.map((slot) => (
          <li key={slot.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
            <p className="min-w-0">
              <span className="font-medium">Position {slot.number}</span>, {SLOT_LABEL[slot.status]}
              {slot.changed_at ? ` since ${formatDate(slot.changed_at)}` : ""}
              {slot.reason ? `. ${slot.reason}` : ""}
            </p>
            {canEdit && slot.status === "open" ? (
              <span className="flex gap-2">
                <Button size="sm" variant="outline" aria-label={`Cancel position ${slot.number}`} onClick={() => setActing({ slot, act: "cancel" })}>Cancel</Button>
                <Button size="sm" variant="outline" aria-label={`Close unfilled, position ${slot.number}`} onClick={() => setActing({ slot, act: "close" })}>Close unfilled</Button>
              </span>
            ) : null}
          </li>
        ))}
      </ul>
      {acting ? (
        <ReasonDialog
          title={acting.act === "cancel" ? `Cancel position ${acting.slot.number}` : `Close position ${acting.slot.number} unfilled`}
          description={
            acting.act === "cancel"
              ? "The position is no longer needed. It leaves the open count and stays in the cancellation record."
              : "Hiring for this position stops without a joiner. It leaves the open count and stays on record."
          }
          confirmLabel={acting.act === "cancel" ? "Cancel position" : "Close position"}
          failure="The position was not changed"
          onClose={() => setActing(null)}
          onConfirm={async (reason) => {
            await said(apiPost(`/intelligence/jobs/${jobId}/slots/${acting.slot.id}/${acting.act}`, { reason }));
            setActing(null);
            toast({ title: acting.act === "cancel" ? "Position cancelled" : "Position closed" });
            onChanged();
          }}
        />
      ) : null}
    </section>
  );
}

export function RequisitionPanel({ jobId }: { jobId: string }) {
  const read = React.useCallback(() => said(apiGet<RequisitionView>(`/intelligence/jobs/${jobId}/requisition`)), [jobId]);
  const { data, error, reload, setData } = useLoaded<RequisitionView>(read);
  const [editing, setEditing] = React.useState(false);

  return (
    <section aria-labelledby="requisition-heading" className="mt-10 border-t border-border pt-8">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h2 id="requisition-heading" className="text-heading">Requisition</h2>
          <p className="text-sm">What was approved for this job. The Intelligence dashboard is calculated from it.</p>
        </div>
        {data?.can_edit && !editing ? (
          <Button variant="outline" onClick={() => setEditing(true)}>Edit requisition</Button>
        ) : null}
      </div>
      {error ? (
        <InlineError action={<Button size="sm" variant="outline" onClick={reload}>Try again</Button>}>The requisition could not be loaded. {error}</InlineError>
      ) : !data ? (
        <LoadingRows rows={2} label="Loading the requisition" />
      ) : editing ? (
        <EditForm
          view={data}
          jobId={jobId}
          onCancel={() => setEditing(false)}
          onSaved={(next) => {
            setData(next);
            setEditing(false);
          }}
        />
      ) : (
        <div className="space-y-6">
          {data.completeness.missing.length ? (
            <p className="text-sm">
              <span className="font-semibold">{data.completeness.completed} of {data.completeness.total} needed facts are filled in.</span> Missing: {data.completeness.missing.join(", ")}.
            </p>
          ) : null}
          <dl className="grid gap-x-6 gap-y-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="font-semibold">Approved</dt>
              <dd>{formatDate(data.approved_at) ?? "Not approved yet"}</dd>
            </div>
            {allRequisitionFields(data).filter((field) => isShown(field, data.requisition as FormValues)).map((field) => (
              <div key={field.key} className="min-w-0">
                <dt className="font-semibold">{field.label}</dt>
                <dd className="break-words">{shown(field, data.requisition, data.currency)}</dd>
              </div>
            ))}
          </dl>
          <Slots jobId={jobId} slots={data.slots} canEdit={data.can_edit} onChanged={reload} />
          {data.changes.length ? (
            <details className="text-sm">
              <summary className="min-h-11 cursor-pointer py-2.5 font-medium">Changes since approval, {data.changes.length}</summary>
              <ul className="space-y-3 pb-2">
                {data.changes.map((change, index) => (
                  <li key={index} className="break-words">
                    <span className="font-medium">{change.field_label}</span>
                    {change.from || change.to ? `: ${change.from ?? "Not set"} to ${change.to ?? "Not set"}.` : "."}
                    {change.reason ? ` ${change.reason}` : ""}
                    <span className="block">{[formatDate(change.changed_at), change.changed_by_name].filter(Boolean).join(", ")}</span>
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </div>
      )}
    </section>
  );
}
