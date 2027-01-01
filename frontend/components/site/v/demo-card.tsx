"use client";

// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.
import { useEffect, useRef, useState, type FormEvent } from "react";

import { DemoBooking } from "@/components/site/demo/demo-booking";
import type { DemoDetails } from "@/components/site/demo/demo-embed";

type Field = Exclude<keyof DemoDetails, "message">;

/** The optional message; the booking webhook cuts at the same length. */
export const MESSAGE_LIMIT = 500;

/** The preview's fields, with its ids, in its order, plus the official mobile (owner, 2026-12-26). */
const FIELDS: { name: Field; id: string; label: string; type: string; autoComplete: string; inputMode?: "numeric" | "tel" }[] = [
  { name: "name", id: "name", label: "Name", type: "text", autoComplete: "name" },
  { name: "company", id: "company", label: "Company", type: "text", autoComplete: "organization" },
  { name: "designation", id: "designation", label: "Designation", type: "text", autoComplete: "organization-title" },
  { name: "email", id: "work-email", label: "Official email", type: "email", autoComplete: "email" },
  { name: "phone", id: "office-mobile", label: "Official mobile number", type: "tel", autoComplete: "tel", inputMode: "tel" },
  { name: "roles", id: "number-of-roles-in-a-year", label: "Number of roles in a year", type: "text", autoComplete: "off", inputMode: "numeric" },
];

const EMPTY: Record<Field, string> = {
  name: "Enter your name.",
  company: "Enter your company.",
  designation: "Enter your designation.",
  email: "Enter your official email.",
  phone: "Enter your official mobile number.",
  roles: "Enter the number of roles in a year.",
};

/**
 * Free mail providers. A demo is booked by a company, so the address must be
 * the company's (owner, 2026-12-26). The providers of the backend's
 * `sender_domain_blocklist` (backend/app/core/config.py), plus their Indian
 * and older domains. A subdomain of one is refused too.
 */
const PERSONAL_EMAIL_DOMAINS = new Set(
  (
    "gmail.com,googlemail.com,yahoo.com,yahoo.co.in,yahoo.in,ymail.com,rocketmail.com,outlook.com,outlook.in," +
    "hotmail.com,hotmail.co.in,live.com,live.in,msn.com,icloud.com,me.com,mac.com,proton.me,protonmail.com," +
    "pm.me,aol.com,gmx.com,gmx.net,mail.com,rediffmail.com,rediff.com,zoho.com,zohomail.com,zohomail.in," +
    "yandex.com,yandex.ru,fastmail.com,tutanota.com,tuta.com,hey.com,mail.ru,inbox.com,hushmail.com,qq.com,163.com,126.com"
  ).split(","),
);

export function isPersonalEmail(email: string): boolean {
  const labels = (email.toLowerCase().split("@").pop() ?? "").split(".");
  return labels.some((_, i) => PERSONAL_EMAIL_DOMAINS.has(labels.slice(i).join(".")));
}

/** The first problem with a field's value, or null. */
export function fieldError(field: Field, raw: string): string | null {
  const value = raw.trim();
  if (!value) return EMPTY[field];
  if (field === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return "Enter an email address such as name@company.com.";
  if (field === "email" && isPersonalEmail(value))
    return "Enter your official email. Personal addresses such as Gmail or Yahoo are not accepted.";
  // People write numbers with spaces, dashes, dots and brackets; a country code may lead with +.
  if (field === "phone" && !/^\+?\d{10,15}$/.test(value.replace(/[\s().-]/g, "")))
    return "Enter your official mobile number, such as +91 98765 43210.";
  if (field === "roles" && !/^[1-9]\d{0,5}$/.test(value)) return "Enter a whole number, such as 12.";
  return null;
}

const LABEL = { color: "var(--ink)", fontSize: "16px", fontWeight: "700" } as const;
const blank: DemoDetails = { name: "", company: "", designation: "", email: "", phone: "", roles: "", message: "" };

/** "Choose a time" checks the fields, then opens the calendar in the same card. */
export function DemoCard() {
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
          <p className="note">Please use your official email and official mobile number. Personal email addresses and numbers are not accepted.</p>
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
          <div>
            <label htmlFor="msg" style={LABEL}>
              Your message (optional)
            </label>
            <textarea
              id="msg"
              name="message"
              rows={3}
              maxLength={MESSAGE_LIMIT}
              className="msgb"
              value={values.message}
              onChange={(e) => {
                const v = e.target.value;
                setValues((old) => ({ ...old, message: v }));
              }}
            />
          </div>
          <p className="note">Then choose a date and a 30-minute slot. Times are in IST.</p>
          <button type="submit" className="btn">
            Choose a time
          </button>
        </form>
      )}
    </div>
  );
}
