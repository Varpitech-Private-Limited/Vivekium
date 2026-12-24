"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";

import { Input } from "@/components/ui/input";
import { buttonClass, Card, Note } from "@/components/site/primitives";

import { DemoBooking } from "./demo-booking";
import type { DemoDetails } from "./demo-embed";

/** CardTitle's look on an h2: the page's sub-headings sit under the h1 (demo-page.tsx matches). */
const CARD_HEADING = "font-display text-card-title font-semibold leading-tight text-ink";

type Field = keyof DemoDetails;

const FIELDS: { name: Field; label: string; type: string; autoComplete: string; inputMode?: "numeric" }[] = [
  { name: "name", label: "Name", type: "text", autoComplete: "name" },
  { name: "company", label: "Company", type: "text", autoComplete: "organization" },
  { name: "designation", label: "Designation", type: "text", autoComplete: "organization-title" },
  { name: "email", label: "Work email", type: "email", autoComplete: "email" },
  { name: "roles", label: "Number of roles in a year", type: "text", autoComplete: "off", inputMode: "numeric" },
];

const EMPTY: Record<Field, string> = {
  name: "Enter your name.",
  company: "Enter your company.",
  designation: "Enter your designation.",
  email: "Enter your work email.",
  roles: "Enter the number of roles in a year.",
};

/** The first problem with a field's value, or null. */
export function fieldError(field: Field, raw: string): string | null {
  const value = raw.trim();
  if (!value) return EMPTY[field];
  if (field === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
    return "Enter an email address such as name@company.com.";
  }
  if (field === "roles" && !/^[1-9]\d{0,5}$/.test(value)) return "Enter a whole number, such as 12.";
  return null;
}

const blank: DemoDetails = { name: "", company: "", designation: "", email: "", roles: "" };

/**
 * Request a demo: the visitor's details, then the existing booking calendar,
 * which carries them into Cal.com's form.
 */
export function DemoRequest() {
  const [values, setValues] = useState<DemoDetails>(blank);
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [details, setDetails] = useState<DemoDetails | null>(null);
  const form = useRef<HTMLFormElement>(null);
  const booking = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (details) booking.current?.focus();
  }, [details]);

  function change(field: Field, value: string) {
    setValues((v) => ({ ...v, [field]: value }));
    // A shown message updates as the visitor fixes it; none appear while typing.
    if (errors[field]) setErrors((e) => ({ ...e, [field]: fieldError(field, value) ?? undefined }));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = Object.fromEntries(
      FIELDS.map(({ name }) => [name, fieldError(name, values[name]) ?? undefined]).filter(([, e]) => e),
    ) as Partial<Record<Field, string>>;
    setErrors(found);
    const first = FIELDS.find(({ name }) => found[name]);
    if (first) {
      form.current?.querySelector<HTMLInputElement>(`#demo-${first.name}`)?.focus();
      return;
    }
    const trimmed = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, v.trim()])) as unknown as DemoDetails;
    setDetails(trimmed);
  }

  return (
    <Card className="gap-4 p-6 sm:p-8">
      <h2 id="demo-request-title" className={CARD_HEADING}>
        Request a demo
      </h2>
      {details ? (
        <DemoBooking ref={booking} details={details} />
      ) : (
        <form ref={form} noValidate onSubmit={submit} aria-labelledby="demo-request-title" className="flex flex-col gap-4">
          {FIELDS.map(({ name, label, ...input }) => {
            const error = errors[name];
            return (
              <div key={name}>
                <label htmlFor={`demo-${name}`} className="text-base font-bold text-ink">
                  {label}
                  <span aria-hidden="true" className="text-violet-700">
                    {" "}
                    *
                  </span>
                </label>
                <Input
                  id={`demo-${name}`}
                  name={name}
                  required
                  aria-invalid={error ? true : undefined}
                  aria-describedby={error ? `demo-${name}-error` : undefined}
                  value={values[name]}
                  onChange={(e) => change(name, e.target.value)}
                  className="mt-1 h-[46px] rounded-xl text-base text-ink"
                  {...input}
                />
                {error ? (
                  <p id={`demo-${name}-error`} className="mt-1.5 text-sm font-medium text-destructive">
                    {error}
                  </p>
                ) : null}
              </div>
            );
          })}
          <Note>Then choose a date and a 30-minute slot. Times are in IST.</Note>
          <button type="submit" className={buttonClass("primary", "w-full")}>
            Choose a time
          </button>
        </form>
      )}
    </Card>
  );
}
