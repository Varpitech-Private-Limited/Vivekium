"use client";

import * as React from "react";
import Link from "next/link";

import { MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../_components/demo-shell";
import { EmailInbox } from "../_components/email-inbox";

/** Every email in the simulation, whoever it was written to. */
export default function AllEmailsPage() {
  const { emails } = useDemo();
  return (
    <>
      <SkipToContent />
      <main id={MAIN_CONTENT_ID} tabIndex={-1} className="mx-auto max-w-6xl px-4 py-8 outline-none sm:px-6">
        <DemoPage
          title="Every email"
          description="Each message the product has sent in this demo, to candidates, leaders and staff."
          actions={
            <Button asChild variant="outline">
              <Link href="/demo-sim">Back to portals</Link>
            </Button>
          }
        >
          <EmailInbox emails={emails} showRecipient />
        </DemoPage>
      </main>
    </>
  );
}
