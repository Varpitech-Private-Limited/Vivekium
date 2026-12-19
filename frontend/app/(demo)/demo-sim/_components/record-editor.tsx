"use client";

// One card that shows a set of records, and edits them in place. Every section
// of a profile is one of these with different fields.
import * as React from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";

import { DetailItem, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";

export interface RecordField<K extends string> {
  key: K;
  label: string;
  required?: boolean;
  type?: "text" | "email" | "tel" | "long";
  options?: string[];
  hint?: string;
}

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function problem(field: RecordField<string>, value: string): string | null {
  if (field.required && !value.trim()) return `Enter ${field.label.toLowerCase()}.`;
  if (field.type === "email" && value.trim() && !EMAIL.test(value.trim())) return "Enter a valid email address.";
  return null;
}

export function RecordEditor<K extends string>({
  title,
  description,
  fields,
  rows,
  addLabel,
  empty,
  onSave,
}: {
  title: string;
  description?: string;
  fields: RecordField<K>[];
  rows: Record<K, string>[];
  /** Set to let people add and remove records; leave out for a single record. */
  addLabel?: string;
  empty?: string;
  onSave: (rows: Record<K, string>[]) => Promise<void>;
}) {
  const { toast } = useToast();
  const prefix = React.useId();
  const [draft, setDraft] = React.useState<Record<K, string>[] | null>(null);
  const [checked, setChecked] = React.useState(false);
  const [saving, setSaving] = React.useState(false);

  const blank = () => Object.fromEntries(fields.map((field) => [field.key, ""])) as Record<K, string>;
  const pick = (row: Record<K, string>) => Object.fromEntries(fields.map((f) => [f.key, row[f.key]])) as Record<K, string>;

  const set = (index: number, key: K, value: string) =>
    setDraft((current) => current && current.map((row, i) => (i === index ? { ...row, [key]: value } : row)));

  const close = () => {
    setDraft(null);
    setChecked(false);
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!draft) return;
    setChecked(true);
    if (draft.some((row) => fields.some((field) => problem(field, row[field.key])))) return;
    setSaving(true);
    await onSave(draft);
    setSaving(false);
    close();
    toast({ title: `${title} saved` });
  };

  return (
    <Section
      title={title}
      description={description}
      actions={
        draft ? null : (
          <Button
            variant="outline"
            size="sm"
            aria-label={`Edit ${title}`}
            onClick={() => setDraft(rows.length ? rows.map(pick) : [blank()])}
          >
            <Pencil aria-hidden="true" /> Edit
          </Button>
        )
      }
    >
      {draft ? (
        <form onSubmit={save} noValidate className="space-y-6">
          {draft.map((row, index) => (
            <fieldset key={index} disabled={saving} className="grid gap-4 border-b border-border pb-6 last-of-type:border-0 last-of-type:pb-0 sm:grid-cols-2">
              <legend className="sr-only">{addLabel ? `${title}, entry ${index + 1}` : title}</legend>
              {fields.map((field) => {
                const id = `${prefix}-${index}-${field.key}`;
                const value = row[field.key];
                return (
                  <FormField
                    key={field.key}
                    label={field.label}
                    htmlFor={id}
                    required={field.required}
                    hint={field.hint}
                    error={checked ? problem(field, value) : null}
                    className={field.type === "long" ? "sm:col-span-2" : undefined}
                  >
                    {field.options ? (
                      <ChoiceField id={id} value={value} options={field.options} onChange={(next) => set(index, field.key, next)} />
                    ) : field.type === "long" ? (
                      <Textarea id={id} rows={4} value={value} onChange={(event) => set(index, field.key, event.target.value)} />
                    ) : (
                      <Input id={id} type={field.type ?? "text"} value={value} onChange={(event) => set(index, field.key, event.target.value)} />
                    )}
                  </FormField>
                );
              })}
              {addLabel ? (
                <div className="sm:col-span-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-label={`Remove entry ${index + 1} from ${title}`}
                    onClick={() => setDraft(draft.filter((_, i) => i !== index))}
                  >
                    <Trash2 aria-hidden="true" /> Remove
                  </Button>
                </div>
              ) : null}
            </fieldset>
          ))}
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={saving}>{saving ? "Saving" : "Save"}</Button>
            <Button type="button" variant="outline" disabled={saving} onClick={close}>Cancel</Button>
            {addLabel ? (
              <Button type="button" variant="ghost" disabled={saving} onClick={() => setDraft([...draft, blank()])}>
                <Plus aria-hidden="true" /> {addLabel}
              </Button>
            ) : null}
          </div>
        </form>
      ) : rows.length === 0 ? (
        <p className="text-sm">{empty ?? "Nothing added yet."}</p>
      ) : (
        <div className="space-y-6">
          {rows.map((row, index) => (
            <dl key={index} className="grid gap-4 border-b border-border pb-6 last:border-0 last:pb-0 sm:grid-cols-2">
              {fields.map((field) => (
                <DetailItem key={field.key} label={field.label} className={field.type === "long" ? "sm:col-span-2" : undefined}>
                  {row[field.key] || "Not added"}
                </DetailItem>
              ))}
            </dl>
          ))}
        </div>
      )}
    </Section>
  );
}

/** Takes the wiring `FormField` adds and puts it on the trigger. */
export function ChoiceField({
  id,
  value,
  options,
  onChange,
  ...aria
}: {
  id: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id} {...aria}>
        <SelectValue placeholder="Choose one" />
      </SelectTrigger>
      <SelectContent>
        {options.map((option) => (
          <SelectItem key={option} value={option}>{option}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
