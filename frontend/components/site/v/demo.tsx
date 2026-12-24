"use client";
/* eslint-disable @next/next/no-img-element */

// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.
import { useEffect, useRef, useState, type FormEvent } from "react";

import { DemoBooking } from "@/components/site/demo/demo-booking";
import type { DemoDetails } from "@/components/site/demo/demo-embed";

type Field = keyof DemoDetails;

/** The preview's five fields, with its ids, in its order. */
const FIELDS: { name: Field; id: string; label: string; type: string; autoComplete: string; inputMode?: "numeric" }[] = [
  { name: "name", id: "name", label: "Name", type: "text", autoComplete: "name" },
  { name: "company", id: "company", label: "Company", type: "text", autoComplete: "organization" },
  { name: "designation", id: "designation", label: "Designation", type: "text", autoComplete: "organization-title" },
  { name: "email", id: "work-email", label: "Work email", type: "email", autoComplete: "email" },
  { name: "roles", id: "number-of-roles-in-a-year", label: "Number of roles in a year", type: "text", autoComplete: "off", inputMode: "numeric" },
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
  if (field === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return "Enter an email address such as name@company.com.";
  if (field === "roles" && !/^[1-9]\d{0,5}$/.test(value)) return "Enter a whole number, such as 12.";
  return null;
}

const LABEL = { color: "var(--ink)", fontSize: "16px", fontWeight: "700" } as const;
const blank: DemoDetails = { name: "", company: "", designation: "", email: "", roles: "" };

/** "Choose a time" checks the fields, then opens the calendar in the same card. */
function DemoCard() {
  const [values, setValues] = useState<DemoDetails>(blank);
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [details, setDetails] = useState<DemoDetails | null>(null);
  const booking = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (details) booking.current?.focus();
  }, [details]);

  function submit(event: FormEvent) {
    event.preventDefault();
    const found: Partial<Record<Field, string>> = {};
    for (const { name } of FIELDS) {
      const e = fieldError(name, values[name]);
      if (e) found[name] = e;
    }
    setErrors(found);
    const first = FIELDS.find(({ name }) => found[name]);
    if (first) return document.getElementById(first.id)?.focus();
    setDetails(Object.fromEntries(Object.entries(values).map(([k, v]) => [k, v.trim()])) as unknown as DemoDetails);
  }

  return (
    <div className="card" style={{ padding: "32px", gap: "16px" }}>
      <h3 id="demo-request-title">Request a demo</h3>
      {details ? (
        <DemoBooking ref={booking} details={details} />
      ) : (
        <form noValidate onSubmit={submit} aria-labelledby="demo-request-title" style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {FIELDS.map(({ name, id, label, ...input }) => (
            <div key={name}>
              <label htmlFor={id} style={LABEL}>
                {label}
              </label>
              <input
                id={id}
                name={name}
                required
                aria-invalid={errors[name] ? true : undefined}
                aria-describedby={errors[name] ? id + "-error" : undefined}
                value={values[name]}
                onChange={(e) => {
                  const v = e.target.value;
                  setValues((old) => ({ ...old, [name]: v }));
                  if (errors[name]) setErrors((old) => ({ ...old, [name]: fieldError(name, v) ?? undefined }));
                }}
                {...input}
              />
              {errors[name] ? (
                <p id={id + "-error"} className="note" style={{ color: "#B42318", marginTop: "6px" }}>
                  {errors[name]}
                </p>
              ) : null}
            </div>
          ))}
          <p className="note">Then choose a date and a 30-minute slot. Times are in IST.</p>
          <button type="submit" className="btn">
            Choose a time
          </button>
        </form>
      )}
    </div>
  );
}

export function DemoPage() {
  return (
    <div className="vs page" id="p-demo">
      <section className="sec sl"><div className="w g2" style={{alignItems: "start"}}><div className="st"><h1>See Vivekium with a role of your own</h1><p className="lead">Bring one role you are filling now. In 30 minutes we will show how Vivekium reads it, and what your leaders would receive.</p><h3>What you can discuss</h3><ul><li>A product demonstration</li><li>Your own use case</li><li>A small pilot</li></ul><img alt="A leader joins a 30-minute video demo of Vivekium" src="/brand/drawings/demo-call.webp" style={{width: "100%", display: "block", borderRadius: "16px"}} /></div><DemoCard /></div></section>
    </div>
  );
}
