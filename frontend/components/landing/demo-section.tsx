import Link from "next/link";

import { Band, BandHeading } from "./band";
import { DemoForm } from "./demo-form";

/** Book Demo (/demo): the request form. */
export function DemoSection() {
  return (
    <Band id="demo" tone="canvas" labelledBy="demo-title">
      <div className="grid gap-10 min-[920px]:grid-cols-[.8fr_1.2fr] min-[920px]:gap-16">
        <div>
          <BandHeading
        as="h1"
            id="demo-title"
            eyebrow="Book Demo"
            title="Thirty minutes. One role."
            lead="Bring a role you are filling now. We show you how it becomes a V-HINT Analysis."
          />
          <p className="mt-5 type-prose text-ink">
            The Vivekium team replies by email with a time and a meeting link.
          </p>
        </div>
        <div className="rounded-xl border border-border bg-surface p-5 sm:p-8">
          <DemoForm />
        </div>
      </div>
    </Band>
  );
}

/** Log in: existing customers continue to their workspace. */
export function LoginSection() {
  return (
    <Band id="login" tone="dark" labelledBy="login-title" className="border-b border-border">
      <div className="grid gap-8 min-[920px]:grid-cols-2 min-[920px]:items-end">
        <BandHeading
          id="login-title"
          eyebrow="Log in"
          title="Continue to your workspace."
          lead="Sign in with your work email and password."
        />
        <div className="flex flex-wrap gap-3 min-[920px]:justify-end">
          <Link
            href="/company/login"
            className="band-cta inline-flex min-h-11 items-center justify-center rounded-lg px-6 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-transparent"
          >
            Company sign in
          </Link>
          <Link
            href="/login"
            className="inline-flex min-h-11 items-center justify-center rounded-lg border border-border px-6 font-medium text-ink hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Candidate sign in
          </Link>
        </div>
      </div>
    </Band>
  );
}
