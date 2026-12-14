import Link from "next/link";

import { SettingsPage } from "@/components/settings-page";
import { EmailSendersCard } from "@/components/email-senders-card";
import { Button } from "@/components/ui/button";
import { Section } from "@/components/page-primitives";

export const metadata = { title: "Settings" };

// The theme toggle lives ONLY here (claude.md rule 10).
export default function OrgSettingsPage() {
  return (
    <SettingsPage>
      <Section
        title="Company email"
        description="Connect your own hiring address so candidate email comes from your company."
        actions={
          <Button asChild size="sm" variant="outline">
            <Link href="/org/settings/email">Set up company email</Link>
          </Button>
        }
        contentClassName="hidden"
      >
        {null}
      </Section>
      {/* Corporate email senders (2026-09-05 spec): the card hides itself
          for accounts without view_email_senders, and shows the list without
          its Add control to a reader who may not manage it. */}
      <EmailSendersCard />
    </SettingsPage>
  );
}
