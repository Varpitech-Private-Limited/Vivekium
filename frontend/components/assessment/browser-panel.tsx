"use client";

// Which browser the assessment needs, said twice in the same card: before the
// terms, and as the refusal on any other browser, with the link to take along.
//
// NO BROWSER LOGO. Google gives out the Chrome logo only to approved partners
// and Apple asks for a licence for the Safari icon, so both names stand beside
// a neutral icon (docs/verification/VOICE_BROWSER_RESEARCH_2027-01-01.md).

import * as React from "react";
import Link from "next/link";
import { Laptop, Monitor } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export const BROWSER_TITLE = "Take this assessment in Google Chrome";
export const BROWSER_TEXT = "On a Mac you can also use Safari.";
export const COPY_FAILED = "The link could not be copied. Select it and copy it yourself.";

const BROWSERS = [
  { icon: Monitor, name: "Google Chrome", text: "On a desktop or laptop computer." },
  {
    icon: Laptop,
    name: "Safari",
    text: "On a Mac. To speak your answers, first switch on Siri or Dictation in System Settings.",
  },
];

/** `refused` is the sentence that says this browser cannot be used. */
export function BrowserPanel({ refused }: { refused?: string }) {
  return (
    <Card className="mx-auto w-full max-w-[500px] rounded-3xl" data-testid={refused ? "unsupported-browser" : "browser-panel"}>
      <CardContent className="space-y-4 p-5 sm:p-8">
        <div className="space-y-1">
          <h2 className="text-subheading font-semibold">{BROWSER_TITLE}</h2>
          <p className="text-sm">{BROWSER_TEXT}</p>
        </div>
        {refused ? (
          <p role="alert" className="text-sm font-medium">
            {refused}
          </p>
        ) : null}
        <ul className="grid gap-3 sm:grid-cols-2">
          {BROWSERS.map(({ icon: Icon, name, text }) => (
            <li key={name} className="space-y-2 rounded-xl border border-border p-4">
              <Icon className="h-5 w-5 text-violet-600" aria-hidden="true" />
              <p className="text-sm font-semibold">{name}</p>
              <p className="text-sm">{text}</p>
            </li>
          ))}
        </ul>
        {refused ? <TakeTheLink /> : null}
        <p className="text-xs text-muted-foreground">
          Google Chrome is a trademark of Google LLC. Safari is a trademark of Apple Inc., registered in the U.S. and
          other countries and regions.
        </p>
      </CardContent>
    </Card>
  );
}

function TakeTheLink() {
  const [said, setSaid] = React.useState<string | null>(null);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setSaid("Link copied");
    } catch (error) {
      console.warn("the assessment link was not copied: " + (error instanceof Error ? error.name : "unknown"));
      setSaid(COPY_FAILED);
    }
  };
  return (
    <div className="space-y-3">
      <p className="select-all break-all rounded-xl border border-border p-3 text-sm">{window.location.href}</p>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" onClick={() => void copy()}>
          Copy link
        </Button>
        <Button variant="outline" asChild>
          <Link href="/portal/applications">Back to Applied Jobs</Link>
        </Button>
      </div>
      <p role="status" className="text-sm empty:hidden">
        {said}
      </p>
    </div>
  );
}
