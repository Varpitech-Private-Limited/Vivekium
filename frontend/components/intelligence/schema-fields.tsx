"use client";

// Draws the fields of `lib/schema-form.ts`. The labels, hints and choices come
// with each field, so the words of a server-described form are the server's.

import * as React from "react";

import { Checkbox } from "@/components/ui/checkbox";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { isShown, type FormFieldSpec, type FormValue, type FormValues } from "@/lib/schema-form";
import { cn } from "@/lib/utils";

/** Radix has no empty choice, and an optional answer must be possible to take back. */
const NONE = "__none";

export function SchemaFields({
  fields,
  values,
  errors,
  onChange,
  idPrefix,
}: {
  fields: FormFieldSpec[];
  values: FormValues;
  errors: Record<string, string>;
  onChange: (key: string, value: FormValue) => void;
  idPrefix: string;
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {fields.filter((field) => isShown(field, values)).map((field) => {
        const id = `${idPrefix}-${field.key}`;
        const value = values[field.key];
        const error = errors[field.key];
        const wide = field.type === "textarea" || field.type === "multi_select" || field.type === "boolean";
        if (field.type === "boolean" || field.type === "multi_select") {
          const picked = Array.isArray(value) ? value : [];
          const boxes =
            field.type === "boolean"
              ? [{ value: "", label: field.label, checked: value === true, toggle: (on: boolean) => onChange(field.key, on) }]
              : (field.options ?? []).map((option) => ({
                  ...option,
                  checked: picked.includes(option.value),
                  toggle: (on: boolean) =>
                    onChange(field.key, on ? [...picked, option.value] : picked.filter((item) => item !== option.value)),
                }));
          return (
            <fieldset key={field.key} className="space-y-2 sm:col-span-2" aria-describedby={error ? `${id}-error` : undefined}>
              {field.type === "multi_select" ? (
                <legend className="text-label font-medium">
                  {field.label}
                  {field.required ? <span className="sr-only"> (required)</span> : null}
                </legend>
              ) : null}
              <div className="flex flex-wrap gap-x-6">
                {boxes.map((box, index) => (
                  <label key={box.value} className="flex min-h-11 items-center gap-2 text-sm">
                    <Checkbox
                      id={index === 0 ? id : undefined}
                      checked={box.checked}
                      onCheckedChange={(on) => box.toggle(on === true)}
                    />
                    {box.label}
                  </label>
                ))}
              </div>
              {field.hint ? <p className="text-body-sm">{field.hint}</p> : null}
              {error ? <p id={`${id}-error`} role="alert" className="text-body-sm font-medium text-destructive">{error}</p> : null}
            </fieldset>
          );
        }
        const text = typeof value === "string" ? value : "";
        return (
          <FormField
            key={field.key}
            label={field.label}
            htmlFor={id}
            required={field.required}
            error={error}
            hint={field.hint ?? undefined}
            className={cn(wide && "sm:col-span-2")}
          >
            {field.type === "select" ? (
              <SelectField
                id={id}
                label={field.label}
                value={text}
                options={[...(field.required ? [] : [{ value: NONE, label: "None" }]), ...(field.options ?? [])]}
                onChange={(next) => onChange(field.key, next === NONE ? "" : next)}
              />
            ) : field.type === "textarea" ? (
              <Textarea id={id} rows={3} value={text} onChange={(event) => onChange(field.key, event.target.value)} />
            ) : (
              <Input
                id={id}
                type={field.type === "text" ? "text" : field.type === "date" ? "date" : "number"}
                inputMode={field.type === "text" || field.type === "date" ? undefined : field.whole ? "numeric" : "decimal"}
                min={field.type === "text" || field.type === "date" ? undefined : field.min ?? 0}
                step={field.type === "text" || field.type === "date" || field.whole ? undefined : "any"}
                value={text}
                onChange={(event) => onChange(field.key, event.target.value)}
              />
            )}
          </FormField>
        );
      })}
    </div>
  );
}

/** Takes the aria wiring `FormField` adds, and gives it to the trigger. */
export function SelectField({
  id,
  label,
  value,
  options,
  onChange,
  placeholder = "Choose one",
  ...aria
}: {
  id: string;
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
  placeholder?: string;
} & React.AriaAttributes) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id} aria-label={label} {...aria}>
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** Puts the caret on the first field that was refused. */
export function focusFirstError(idPrefix: string, fields: FormFieldSpec[], errors: Record<string, string>) {
  const first = fields.find((field) => errors[field.key]);
  if (first) document.getElementById(`${idPrefix}-${first.key}`)?.focus();
}
