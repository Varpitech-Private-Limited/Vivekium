"use client";

// Central HR Configuration: one guided form per item, drawn from the server's
// own field list. An item is never edited. It is ended, and the next one added,
// so a past result can always be explained.

import * as React from "react";

import { ErrorState, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { formatDate } from "@/lib/intelligence";
import type { Configuration, ConfigurationItem, ConfigurationKind, ConfigurationSource } from "@/lib/intelligence-forms";
import { formErrors, formPayload, formValues, type FormFieldSpec } from "@/lib/schema-form";
import { focusFirstError, SchemaFields } from "./schema-fields";
import { useLoaded, useSubmit } from "./use-submit";

const FROM: FormFieldSpec = { key: "effective_from", label: "In effect from", type: "date", required: true };
const TO: FormFieldSpec = { key: "effective_to", label: "In effect until", type: "date", hint: "Leave empty while it still applies." };

function AddForm({ kind, source, onDone, onCancel }: { kind: ConfigurationKind; source: ConfigurationSource; onDone: () => void; onCancel: () => void }) {
  const fields = React.useMemo(
    () => [...kind.fields, FROM, kind.period_required ? { ...TO, required: true, hint: null } : TO],
    [kind],
  );
  const [values, setValues] = React.useState(() => formValues(fields, null));
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const { busy, submit } = useSubmit();
  const { toast } = useToast();
  const prefix = `config-${kind.kind}`;

  const save = (event: React.FormEvent) => {
    event.preventDefault();
    const found = formErrors(fields, values);
    if (!found.effective_to && values.effective_to && values.effective_to < values.effective_from) {
      found.effective_to = "The end cannot be before the start.";
    }
    setErrors(found);
    if (Object.keys(found).length) return focusFirstError(prefix, fields, found);
    void submit("That was not saved", async () => {
      const { effective_from, effective_to } = formPayload([FROM, TO], values) as { effective_from: string; effective_to: string | null };
      await source.add(kind.kind, formPayload(kind.fields, values), effective_from, effective_to);
      toast({ title: `${kind.label} saved` });
      onDone();
    });
  };

  return (
    <form noValidate onSubmit={save} aria-label={`Add ${kind.label}`} className="mt-4 space-y-4 rounded-xl border border-border bg-surface p-5">
      <SchemaFields
        fields={fields}
        values={values}
        errors={errors}
        idPrefix={prefix}
        onChange={(key, value) => setValues((current) => ({ ...current, [key]: value }))}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>{busy ? "Saving" : "Save"}</Button>
        <Button type="button" variant="outline" onClick={onCancel} disabled={busy}>Cancel</Button>
      </div>
    </form>
  );
}

function EndDialog({ item, source, onDone, onClose }: { item: ConfigurationItem; source: ConfigurationSource; onDone: () => void; onClose: () => void }) {
  const [on, setOn] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const { busy, submit } = useSubmit();
  const { toast } = useToast();
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>End this item</DialogTitle>
          <DialogDescription>
            {item.summary}. It stays in the history and in results up to that day. Add a new item for what applies next.
          </DialogDescription>
        </DialogHeader>
        <FormField label="Last day in effect" htmlFor="config-end" required error={error}>
          <Input id="config-end" type="date" min={item.effective_from} value={on} onChange={(event) => setOn(event.target.value)} />
        </FormField>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={busy}>Cancel</Button>
          <Button
            disabled={busy}
            onClick={() => {
              if (!on) return setError("Choose the last day.");
              if (on < item.effective_from) return setError("The last day cannot be before the item started.");
              setError(null);
              void submit("The item was not ended", async () => {
                await source.end(item.id, on);
                toast({ title: "Item ended" });
                onDone();
              });
            }}
          >
            {busy ? "Saving" : "End item"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

const span = (item: ConfigurationItem) =>
  `${formatDate(item.effective_from)} ${item.effective_to ? `to ${formatDate(item.effective_to)}` : "onwards"}`;

function KindSection({ kind, source, reload }: { kind: ConfigurationKind; source: ConfigurationSource; reload: () => void }) {
  const [adding, setAdding] = React.useState(false);
  const [ending, setEnding] = React.useState<ConfigurationItem | null>(null);
  const live = kind.items.filter((item) => item.status !== "ended");
  const ended = kind.items.filter((item) => item.status === "ended");
  return (
    <section id={kind.kind} aria-labelledby={`${kind.kind}-title`} className="scroll-mt-32 border-t border-border py-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h2 id={`${kind.kind}-title`} className="text-subheading font-semibold">{kind.label}</h2>
          <p className="mt-1 text-sm">{kind.description}</p>
        </div>
        {adding ? null : (
          <Button variant="outline" onClick={() => setAdding(true)} aria-label={`Add ${kind.label}`}>Add</Button>
        )}
      </div>
      {kind.missing ? (
        <p className="mt-3 text-sm">
          <span className="font-semibold">{kind.unlocks.length ? "Still missing." : "Not set."}</span> {kind.missing_reason}
          {kind.unlocks.length ? ` It is needed for: ${kind.unlocks.join(", ")}.` : ""}
        </p>
      ) : null}
      {adding ? (
        <AddForm
          kind={kind}
          source={source}
          onCancel={() => setAdding(false)}
          onDone={() => {
            setAdding(false);
            reload();
          }}
        />
      ) : null}
      {live.length ? (
        <ul className="mt-4 divide-y divide-border border-y border-border text-sm">
          {live.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="min-w-0">
                <p className="break-words font-medium">{item.summary}</p>
                <p>{item.status === "scheduled" ? "Starts later: " : ""}{span(item)}{item.created_by_name ? `, added by ${item.created_by_name}` : ""}</p>
              </div>
              <Button size="sm" variant="outline" onClick={() => setEnding(item)} aria-label={`End ${item.summary}`}>End</Button>
            </li>
          ))}
        </ul>
      ) : null}
      {ended.length ? (
        <details className="mt-3 text-sm">
          <summary className="min-h-11 cursor-pointer py-2.5 font-medium">History, {ended.length} ended</summary>
          <ul className="space-y-2 pb-2">
            {ended.map((item) => (
              <li key={item.id} className="break-words">{item.summary}, {span(item)}{item.created_by_name ? `, added by ${item.created_by_name}` : ""}</li>
            ))}
          </ul>
        </details>
      ) : null}
      {ending ? (
        <EndDialog
          item={ending}
          source={source}
          onClose={() => setEnding(null)}
          onDone={() => {
            setEnding(null);
            reload();
          }}
        />
      ) : null}
    </section>
  );
}

export function ConfigurationView({ source }: { source: ConfigurationSource }) {
  const { data, error, reload } = useLoaded<Configuration>(source.read);
  if (error) {
    return (
      <ErrorState title="The configuration could not be loaded" description={error} action={<Button variant="outline" onClick={reload}>Try again</Button>} />
    );
  }
  if (!data) return <LoadingRows rows={6} label="Loading the configuration" />;
  const needed = data.kinds.filter((kind) => kind.unlocks.length);
  const missing = needed.filter((kind) => kind.missing);
  return (
    <div>
      <section aria-label="What is missing" className="mb-8 text-sm">
        {missing.length ? (
          <>
            <p className="font-semibold">{missing.length} of the {needed.length} items that results depend on have no entry for today.</p>
            <ul className="mt-2 flex flex-wrap gap-x-5">
              {missing.map((kind) => (
                <li key={kind.kind}>
                  <a href={`#${kind.kind}`} className="inline-flex min-h-11 items-center font-medium underline underline-offset-2">{kind.label}</a>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="font-semibold">Every item that results depend on has an entry for today.</p>
        )}
      </section>
      {data.kinds.map((kind) => <KindSection key={kind.kind} kind={kind} source={source} reload={reload} />)}
    </div>
  );
}
