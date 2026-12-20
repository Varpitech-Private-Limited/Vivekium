import Link from "next/link";

import { SettingsPage } from "@/components/settings-page";
import { Button } from "@/components/ui/button";
import { Section } from "@/components/page-primitives";

export const metadata = { title: "Settings" };

// The theme toggle lives ONLY here (claude.md rule 10).
export default function OrgSettingsPage() {
  return (
    <SettingsPage>
      <Section
        title="Your mailbox"
        description="Connect the Google or Microsoft mailbox you send candidate email from."
        actions={
          <Button asChild size="sm" variant="outline">
            <Link href="/org/settings/email">Manage your mailbox</Link>
          </Button>
        }
        contentClassName="hidden"
      >
        {null}
      </Section>
    </SettingsPage>
  );
}
