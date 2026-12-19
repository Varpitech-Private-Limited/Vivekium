"use client";

import * as React from "react";

import { useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";
import { EmailInbox } from "../../_components/email-inbox";

/** Everything the company's workspace has sent: to leaders, staff and candidates. */
export default function CompanyEmailsPage() {
  const state = useDemo();
  const me = state.personas.find((persona) => persona.id === state.session.company);
  return (
    <DemoPage title="Emails" description="Every email this workspace has sent or received. Nothing is really delivered.">
      <EmailInbox emails={state.emails.filter((email) => email.from === me?.organisation || email.to === me?.email)} showRecipient />
    </DemoPage>
  );
}
