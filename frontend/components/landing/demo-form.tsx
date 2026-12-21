"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { REQUEST_ACCESS_HREF } from "@/lib/site";

const FIELDS = [
  { name: "name", label: "Name", type: "text", autoComplete: "name", required: true },
  { name: "email", label: "Work email", type: "email", autoComplete: "email", required: true },
  { name: "mobile", label: "Mobile number (+91)", type: "tel", autoComplete: "tel", required: false },
  { name: "company", label: "Company", type: "text", autoComplete: "organization", required: false },
  { name: "role", label: "The role you want to start with", type: "text", autoComplete: "off", required: false },
  { name: "date", label: "Preferred date", type: "date", autoComplete: "off", required: false },
  { name: "time", label: "Preferred time (IST)", type: "time", autoComplete: "off", required: false },
] as const;

export const CONTACT_CONSENT = "I agree that the Vivekium team may contact me about this demo.";

export const MISSING_DETAILS = "Add your name and a work email so we can confirm the slot.";
export const MISSING_CONSENT = "Tick the box to let the Vivekium team contact you about this demo.";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * MAILTO HANDOFF, NOT A STORED REQUEST. There is no backend endpoint for demo
 * requests yet (the mail stack is T-03). Name, a valid work email and the
 * contact agreement are required (LANDING_PAGE.md section 5); then the
 * visitor's mail client opens, addressed to the site's published contact,
 * with the answers in the body. Nothing is recorded by us until the visitor
 * sends that email.
 */
export function DemoForm() {
  const [message, setMessage] = useState<string | null>(null);
  const [invalid, setInvalid] = useState<"details" | "consent" | null>(null);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const value = (name: string) => String(data.get(name) ?? "").trim();
    if (!value("name") || !EMAIL.test(value("email"))) {
      setInvalid("details");
      setMessage(MISSING_DETAILS);
      return;
    }
    if (data.get("consent") !== "yes") {
      setInvalid("consent");
      setMessage(MISSING_CONSENT);
      return;
    }
    setInvalid(null);
    const body = [...FIELDS.map((f) => `${f.label}: ${value(f.name)}`), CONTACT_CONSENT].join("\r\n");
    const base = REQUEST_ACCESS_HREF.split("?")[0];
    window.location.href = `${base}?subject=${encodeURIComponent("Book Demo")}&body=${encodeURIComponent(body)}`;
    setMessage("Your email app is opening with your request. Nothing is sent until you send it.");
  }

  return (
    <form onSubmit={onSubmit} noValidate aria-label="Book a demo" className="space-y-6">
      <div className="grid gap-5 sm:grid-cols-2">
        {FIELDS.map((f) => (
          <div key={f.name} className="space-y-2">
            <Label htmlFor={`demo-${f.name}`}>{f.label}</Label>
            <Input
              id={`demo-${f.name}`}
              name={f.name}
              type={f.type}
              autoComplete={f.autoComplete}
              required={f.required}
              aria-invalid={invalid === "details" && f.required ? true : undefined}
              aria-describedby={f.required ? "demo-status" : undefined}
            />
          </div>
        ))}
      </div>
      <div className="flex items-start gap-3">
        <input
          id="demo-consent"
          name="consent"
          type="checkbox"
          value="yes"
          required
          aria-invalid={invalid === "consent" ? true : undefined}
          aria-describedby="demo-status"
          className="mt-1 h-5 w-5 shrink-0 accent-[hsl(var(--navy-600))] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        />
        <Label htmlFor="demo-consent" className="text-base font-normal leading-7">
          {CONTACT_CONSENT}
        </Label>
      </div>
      <Button type="submit" size="lg">
        Book my demo
      </Button>
      <p id="demo-status" role="status" className="text-sm text-ink">
        {message}
      </p>
    </form>
  );
}
