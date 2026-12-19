"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { REQUEST_ACCESS_HREF } from "@/lib/site";

const FIELDS = [
  { name: "name", label: "Name", type: "text", autoComplete: "name" },
  { name: "email", label: "Work email", type: "email", autoComplete: "email" },
  { name: "mobile", label: "Mobile number (+91)", type: "tel", autoComplete: "tel" },
  { name: "company", label: "Company", type: "text", autoComplete: "organization" },
  { name: "role", label: "The role you would run first", type: "text", autoComplete: "off" },
] as const;

const WHEN = [
  { name: "date", label: "Preferred date", type: "date" },
  { name: "time", label: "Preferred time (IST)", type: "time" },
] as const;

export const MOBILE_CONSENT =
  "By sharing your mobile number, you agree that Vivekium may contact you about this demo. We do not share it.";

export const MISSING_DETAILS = "Add your name and a work email so we can confirm the slot.";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * MAILTO HANDOFF, NOT A STORED REQUEST. There is no backend endpoint for demo
 * requests yet (the mail stack is T-03). Name and a valid work email are
 * required (LANDING_PAGE.md section 5); then the visitor's mail client opens,
 * addressed to the site's published contact, with the answers in the body.
 * Nothing is recorded by us until the visitor sends that email.
 */
export function DemoForm() {
  const [message, setMessage] = useState<string | null>(null);
  const [invalid, setInvalid] = useState(false);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const value = (name: string) => String(data.get(name) ?? "").trim();
    if (!value("name") || !EMAIL.test(value("email"))) {
      setInvalid(true);
      setMessage(MISSING_DETAILS);
      return;
    }
    setInvalid(false);
    const body = [...FIELDS, ...WHEN].map((f) => `${f.label}: ${value(f.name)}`).join("\r\n");
    const base = REQUEST_ACCESS_HREF.split("?")[0];
    window.location.href = `${base}?subject=${encodeURIComponent("Book Demo")}&body=${encodeURIComponent(body)}`;
    setMessage("Your email app is opening with your request. Nothing is sent until you send it.");
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-5">
      <div className="grid gap-5 min-[920px]:grid-cols-2">
        {FIELDS.map((f) => (
          <div key={f.name} className="space-y-2">
            <Label htmlFor={`demo-${f.name}`}>{f.label}</Label>
            <Input
              id={`demo-${f.name}`}
              name={f.name}
              type={f.type}
              autoComplete={f.autoComplete}
              required={f.name === "name" || f.name === "email"}
              aria-invalid={invalid && (f.name === "name" || f.name === "email") ? true : undefined}
              aria-describedby={
                f.name === "mobile" ? "demo-mobile-consent" : f.name === "name" || f.name === "email" ? "demo-status" : undefined
              }
            />
            {f.name === "mobile" ? (
              <p id="demo-mobile-consent" className="text-sm text-muted-foreground">
                {MOBILE_CONSENT}
              </p>
            ) : null}
          </div>
        ))}
        {WHEN.map((f) => (
          <div key={f.name} className="space-y-2">
            <Label htmlFor={`demo-${f.name}`}>{f.label}</Label>
            <Input id={`demo-${f.name}`} name={f.name} type={f.type} />
          </div>
        ))}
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
