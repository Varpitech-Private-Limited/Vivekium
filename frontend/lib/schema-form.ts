// A form described by a list of fields: Central HR Configuration, expenses and
// the requisition all use it. The server validates; this says so before the trip.

export interface FormFieldSpec {
  key: string;
  label: string;
  type: "text" | "textarea" | "number" | "money" | "percent" | "date" | "select" | "multi_select" | "boolean";
  required?: boolean;
  options?: { value: string; label: string }[] | null;
  hint?: string | null;
  min?: number;
  /** A count: half a position is refused here, before the trip. */
  whole?: boolean;
  /** Shown, and required, only while another field holds this value. */
  show_if?: { field: string; equals: string | boolean } | null;
}

export type FormValue = string | string[] | boolean;
export type FormValues = Record<string, FormValue>;

const NUMERIC = new Set(["number", "money", "percent"]);

export const isShown = (field: FormFieldSpec, values: FormValues): boolean =>
  !field.show_if || (values[field.show_if.field] ?? false) === field.show_if.equals;

const isBlank = (value: FormValue | undefined): boolean =>
  value === undefined || (typeof value === "string" ? !value.trim() : Array.isArray(value) && value.length === 0);

/** The first problem of each shown field, by key. Empty means it can be sent. */
export function formErrors(fields: FormFieldSpec[], values: FormValues): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const field of fields) {
    if (!isShown(field, values)) continue;
    const value = values[field.key];
    if (isBlank(value)) {
      if (field.required) errors[field.key] = `${field.label} is needed.`;
      continue;
    }
    if (!NUMERIC.has(field.type)) continue;
    const number = Number(value);
    const min = field.min ?? 0;
    if (!Number.isFinite(number)) errors[field.key] = "Enter a number.";
    else if (number < min) errors[field.key] = `Enter ${min} or more.`;
    else if (field.type === "percent" && number > 100) errors[field.key] = "Enter 100 or less.";
    else if (field.whole && !Number.isInteger(number)) errors[field.key] = "Enter a whole number.";
  }
  return errors;
}

/** What is sent: numbers as numbers, blanks as null, and a hidden field as null. */
export function formPayload(fields: FormFieldSpec[], values: FormValues): Record<string, unknown> {
  return Object.fromEntries(
    fields.map((field) => {
      const value = values[field.key];
      if (field.type === "boolean") return [field.key, isShown(field, values) && value === true];
      if (!isShown(field, values) || isBlank(value)) return [field.key, field.type === "multi_select" ? [] : null];
      if (NUMERIC.has(field.type)) return [field.key, Number(value)];
      return [field.key, typeof value === "string" ? value.trim() : value];
    }),
  );
}

/** Stored values, as the form holds them. */
export function formValues(fields: FormFieldSpec[], stored: Record<string, unknown> | null | undefined): FormValues {
  return Object.fromEntries(
    fields.map((field) => {
      const value = stored?.[field.key];
      if (field.type === "boolean") return [field.key, value === true];
      if (field.type === "multi_select") return [field.key, Array.isArray(value) ? value.map(String) : []];
      return [field.key, value === null || value === undefined ? "" : String(value)];
    }),
  );
}
