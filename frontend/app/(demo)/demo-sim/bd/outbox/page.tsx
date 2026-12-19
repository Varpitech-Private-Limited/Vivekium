"use client";

import { useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";
import { EmailInbox } from "../../_components/email-inbox";

export default function OutboxPage() {
  const { emails } = useDemo();
  return (
    <DemoPage title="Outbox" description="Messages you wrote from BD Reach. Nothing is really sent.">
      <EmailInbox emails={emails.filter((email) => email.template === "outreach")} showRecipient />
    </DemoPage>
  );
}
