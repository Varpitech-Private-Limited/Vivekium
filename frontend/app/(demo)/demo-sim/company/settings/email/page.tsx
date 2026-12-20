"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { Section } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { findStaff, type StaffMember } from "@/lib/demo-sim/workspace";
import { CompanyPage, useRun, useWorkspace } from "../../../_components/workspace";

const PROVIDERS = ["Google (Workspace or Gmail)", "Microsoft (365 or Outlook)"];

/** Each person's own mailbox (W-70): nothing typed, and nobody else's to change. */
export default function YourMailboxPage() {
  const { me } = useWorkspace();
  const { busy, run } = useRun();
  if (!me) return null;
  const mailbox = me.mailbox ?? null;

  const setMailbox = (next: StaffMember["mailbox"], title: string) =>
    run(
      (draft) => {
        const self = findStaff(draft, me.id);
        if (self) self.mailbox = next;
      },
      { title },
    );

  return (
    <CompanyPage
      title="Your mailbox"
      needs={["connect_own_mailbox"]}
      description="Connect the Google or Microsoft mailbox you send candidate email from. In this demo no mailbox is contacted."
      actions={<Button asChild variant="outline"><Link href="/demo-sim/company/settings"><ArrowLeft aria-hidden="true" /> Settings</Link></Button>}
    >
      <Section
        title="Your mailbox"
        description="Candidate email you send leaves from this mailbox. Without one, it leaves from the Vivekium address under your company's name. Only you can connect or disconnect it."
        contentClassName="space-y-4"
      >
        {mailbox ? (
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <p className="min-w-0"><span className="block break-all font-semibold">{mailbox.email}</span>{mailbox.provider}. Replies are read.</p>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="brand">Connected</Badge>
              <ConfirmButton
                variant="outline"
                size="sm"
                disabled={busy}
                title={`Disconnect ${mailbox.email}?`}
                description="Your candidate email goes out from Vivekium until you connect a mailbox again."
                confirmLabel="Disconnect"
                onConfirm={() => void setMailbox(null, "Mailbox disconnected")}
              >
                Disconnect
              </ConfirmButton>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-sm">Choose where your mailbox is, then sign in there as yourself.</p>
            <div className="flex flex-wrap gap-3">
              {PROVIDERS.map((provider) => (
                <ConfirmButton
                  key={provider}
                  variant="outline"
                  disabled={busy}
                  destructive={false}
                  title={`Sign in to ${provider} as ${me.email}?`}
                  description="This stands in for the provider's sign-in and approval page. No account is opened and no password is asked for."
                  confirmLabel="Approve"
                  onConfirm={() => void setMailbox({ email: me.email, provider }, "Mailbox connected")}
                >
                  Connect {provider}
                </ConfirmButton>
              ))}
            </div>
          </div>
        )}
      </Section>
    </CompanyPage>
  );
}
