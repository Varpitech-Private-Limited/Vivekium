import Link from "next/link";

import { Band, BandHeading } from "./band";
import { DemoForm } from "./demo-form";

/** Book Demo (/demo): what the demo is, then the request form. */
export function DemoSection() {
  return (
    <Band id="demo" tone="canvas" labelledBy="demo-title">
      <BandHeading as="h1" id="demo-title" title="Book a product demo with the Vivekium team">
        <p>
          Tell us a little about you and your company, and the Vivekium team will walk you through the product on a
          role you want to fill.
        </p>
      </BandHeading>
      <div className="mt-10 rounded-xl border border-border bg-surface p-5 sm:p-8">
        <DemoForm />
      </div>
    </Band>
  );
}

/** Log in: existing customers continue to their workspace. */
export function LoginSection() {
  return (
    <Band id="login" tone="dark" labelledBy="login-title" className="border-b border-border">
      <div className="grid gap-8 min-[1024px]:grid-cols-[minmax(0,1fr)_auto] min-[1024px]:items-end">
        <BandHeading id="login-title" title="Already a customer">
          <p>Sign in to continue to your workspace.</p>
        </BandHeading>
        <div className="flex flex-wrap gap-3">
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
