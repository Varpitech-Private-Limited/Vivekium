"use client";

import { DemoPage } from "../../_components/demo-shell";
import { EmailInbox } from "../../_components/email-inbox";
import { useCandidate } from "../../_components/use-candidate";

export default function CandidateEmailsPage() {
  const { candidate, state } = useCandidate();
  return (
    <DemoPage title="Emails" description="What would arrive in your own mailbox. Nothing is really sent.">
      <EmailInbox emails={state.emails.filter((email) => email.to === candidate.profile.email)} />
    </DemoPage>
  );
}
