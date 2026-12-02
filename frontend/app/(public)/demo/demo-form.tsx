"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { REQUEST_ACCESS_HREF } from "@/lib/site";

const FIELDS = [
  { name: "name", label: "Name", type: "text", autoComplete: "name" },
  { name: "email", label: "Work email", type: "email", autoComplete: "email" },
  { name: "mobile", label: "Mobile number", type: "tel", autoComplete: "tel" },
  { name: "company", label: "Company", type: "text", autoComplete: "organization" },
  { name: "role", label: "The role you would run first", type: "text", autoComplete: "off" },
] as const;

const WHEN = [
  { name: "date", label: "Preferred date", type: "date" },
  { name: "time", label: "Preferred time", type: "time" },
] as const;

/**
 * MAILTO HANDOFF, NOT A STORED REQUEST. There is no backend endpoint for demo
 * requests. On submit the browser's native validation runs first (every field is
 * required), then we open the visitor's mail client addressed to the site's
 * published contact (REQUEST_ACCESS_HREF) with the answers in the body. Nothing
 * is recorded by us until the visitor sends that email.
 */
export function DemoForm() {
  const [opened, setOpened] = useState(false);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const all = [...FIELDS, ...WHEN];
    const body = all.map((f) => `${f.label}: ${String(data.get(f.name) ?? "").trim()}`).join("\r\n");
    const base = REQUEST_ACCESS_HREF.split("?")[0];
    window.location.href = `${base}?subject=${encodeURIComponent("Book Demo")}&body=${encodeURIComponent(body)}`;
    setOpened(true);
  }

  return (
    <form onSubmit={onSubmit} className="mt-10 space-y-5">
      {FIELDS.map((f) => (
        <div key={f.name} className="space-y-2">
          <Label htmlFor={`demo-${f.name}`}>{f.label}</Label>
          <Input id={`demo-${f.name}`} name={f.name} type={f.type} autoComplete={f.autoComplete} required />
        </div>
      ))}
      <div className="grid gap-5 sm:grid-cols-2">
        {WHEN.map((f) => (
          <div key={f.name} className="space-y-2">
            <Label htmlFor={`demo-${f.name}`}>{f.label}</Label>
            <Input id={`demo-${f.name}`} name={f.name} type={f.type} required />
          </div>
        ))}
      </div>
      <Button type="submit" size="lg">
        Book my demo
      </Button>
      <p role="status" className="text-sm">
        {opened ? "Your email app is opening with your request. Nothing is sent until you send it." : null}
      </p>
    </form>
  );
}
