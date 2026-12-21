"use client";

// Recruitment expenses. Planned, approved, committed and actual amounts are
// separate entries and are never added together. An entry is voided with a
// reason, not edited.

import * as React from "react";

import { EmptyState, ErrorState, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { formatDate } from "@/lib/intelligence";
import type { Expense, Expenses, ExpenseSource } from "@/lib/intelligence-forms";
import { formErrors, formPayload, formValues, type FormFieldSpec } from "@/lib/schema-form";
import { cn } from "@/lib/utils";
import { ReasonDialog } from "./reason-dialog";
import { focusFirstError, SchemaFields } from "./schema-fields";
import { useLoaded, useSubmit } from "./use-submit";

function ExpenseForm({ fields, source, onDone, onCancel }: { fields: FormFieldSpec[]; source: ExpenseSource; onDone: () => void; onCancel: () => void }) {
  const [values, setValues] = React.useState(() => formValues(fields, null));
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const { busy, submit } = useSubmit();
  const { toast } = useToast();
  return (
    <form
      noValidate
      aria-label="Record an expense"
      className="mb-8 space-y-4 rounded-xl border border-border bg-surface p-5"
      onSubmit={(event) => {
        event.preventDefault();
        const found = formErrors(fields, values);
        setErrors(found);
        if (Object.keys(found).length) return focusFirstError("expense", fields, found);
        void submit("The expense was not saved", async () => {
          await source.add(formPayload(fields, values));
          toast({ title: "Expense saved" });
          onDone();
        });
      }}
    >
      <SchemaFields
        fields={fields}
        values={values}
        errors={errors}
        idPrefix="expense"
        onChange={(key, value) => setValues((current) => ({ ...current, [key]: value }))}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>{busy ? "Saving" : "Save expense"}</Button>
        <Button type="button" variant="outline" onClick={onCancel} disabled={busy}>Cancel</Button>
      </div>
    </form>
  );
}

export function ExpensesView({ source }: { source: ExpenseSource }) {
  const { data, error, reload } = useLoaded<Expenses>(source.read);
  const [adding, setAdding] = React.useState(false);
  const [voiding, setVoiding] = React.useState<Expense | null>(null);
  const { toast } = useToast();
  if (error) {
    return <ErrorState title="The expenses could not be loaded" description={error} action={<Button variant="outline" onClick={reload}>Try again</Button>} />;
  }
  if (!data) return <LoadingRows rows={4} label="Loading the expenses" />;
  const record = <Button onClick={() => setAdding(true)}>Record an expense</Button>;
  return (
    <div>
      {adding ? (
        <ExpenseForm
          fields={data.fields}
          source={source}
          onCancel={() => setAdding(false)}
          onDone={() => {
            setAdding(false);
            reload();
          }}
        />
      ) : data.items.length ? (
        <div className="mb-6">{record}</div>
      ) : null}
      {data.items.length ? (
        <ul className="divide-y divide-border border-y border-border text-sm">
          {data.items.map((item) => (
            <li key={item.id} className="flex flex-wrap items-start justify-between gap-3 py-4">
              <div className="min-w-0 flex-1 space-y-0.5">
                <p className={cn("font-semibold", item.voided_at && "line-through")}>{item.amount_display}, {item.category_label}</p>
                <p>{[item.kind_label, formatDate(item.spent_on), item.job_title ?? "Shared by several jobs", item.vendor, item.evidence_reference].filter(Boolean).join(", ")}</p>
                {item.description ? <p className="break-words">{item.description}</p> : null}
                {item.voided_at ? <p>Voided {formatDate(item.voided_at)}{item.void_reason ? `: ${item.void_reason}` : ""}</p> : null}
              </div>
              {item.voided_at ? null : (
                <Button size="sm" variant="outline" onClick={() => setVoiding(item)} aria-label={`Void ${item.amount_display}, ${item.category_label}`}>Void</Button>
              )}
            </li>
          ))}
        </ul>
      ) : adding ? null : (
        <EmptyState title="No expenses recorded" description="Cost results stay without a number until actual spend is recorded here." action={record} />
      )}
      {voiding ? (
        <ReasonDialog
          title="Void this expense"
          description={`${voiding.amount_display}, ${voiding.category_label}. It stays in the list and leaves every cost result.`}
          confirmLabel="Void expense"
          failure="The expense was not voided"
          onClose={() => setVoiding(null)}
          onConfirm={async (reason) => {
            await source.void(voiding.id, reason);
            setVoiding(null);
            toast({ title: "Expense voided" });
            reload();
          }}
        />
      ) : null}
    </div>
  );
}
