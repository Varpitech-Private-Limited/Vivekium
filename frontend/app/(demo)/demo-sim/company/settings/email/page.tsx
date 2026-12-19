"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, Mail } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { EmptyState, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { EMAIL, workspaceFor, type Workspace } from "@/lib/demo-sim/workspace";
import { CompanyPage, useRun, useWorkspace } from "../../../_components/workspace";

const PROVIDERS = ["Google Workspace", "Microsoft 365"];

export default function CompanyEmailPage() {
  const { me, workspace, can } = useWorkspace();
  const { busy, run } = useRun();
  const [email, setEmail] = React.useState("");
  if (!me) return null;
  const mailbox = workspace?.mailbox ?? null;
  const canConnect = can("authorize_email_senders");
  const address = email.trim();
  const valid = EMAIL.test(address);

  const setMailbox = (next: Workspace["mailbox"], title: string) =>
    run(
      (draft) => {
        workspaceFor(draft, me.companyId).mailbox = next;
      },
      { title },
    );

  return (
    <CompanyPage
      title="Company email"
      needs={["view_email_senders"]}
      description="Send candidate email from your own hiring address. In this demo no mailbox is contacted."
      actions={<Button asChild variant="outline"><Link href="/demo-sim/company/settings"><ArrowLeft aria-hidden="true" /> Settings</Link></Button>}
    >
      <div className="max-w-3xl space-y-6">
        <ReadOnlyNotice canEdit={canConnect} resource="company email" message="Only the Company Owner can connect or disconnect a mailbox." />
        {canConnect && !mailbox ? (
          <Section title="Connect your hiring mailbox" description="You only sign in and approve. There is nothing to set up in DNS or email settings." contentClassName="space-y-4">
            <FormField label="Hiring email address" htmlFor="mailbox-email" hint="For example hiring@northwind.example" error={address && !valid ? "Enter a valid email address." : null}>
              <Input id="mailbox-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
            </FormField>
            <div className="flex flex-wrap gap-3">
              {PROVIDERS.map((provider) => (
                <ConfirmButton
                  key={provider}
                  variant="outline"
                  disabled={busy || !valid}
                  destructive={false}
                  title={`Approve ${address} with ${provider}?`}
                  description="This stands in for the sign-in and approval page. No account is opened and no password is asked for."
                  confirmLabel="Approve"
                  onConfirm={() => void setMailbox({ email: address, provider }, "Mailbox connected").then((ok) => ok && setEmail(""))}
                >
                  Connect {provider}
                </ConfirmButton>
              ))}
            </div>
          </Section>
        ) : null}
        <Section title="Connected mailbox">
          {mailbox ? (
            <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
              <p className="min-w-0"><span className="block break-all font-semibold">{mailbox.email}</span>{mailbox.provider}. Replies are read.</p>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="brand">Connected</Badge>
                {canConnect ? (
                  <ConfirmButton
                    variant="outline"
                    size="sm"
                    disabled={busy}
                    title={`Disconnect ${mailbox.email}?`}
                    description="Candidate email goes out from Vivekium until you connect a mailbox again."
                    confirmLabel="Disconnect"
                    onConfirm={() => void setMailbox(null, "Mailbox disconnected")}
                  >
                    Disconnect
                  </ConfirmButton>
                ) : null}
              </div>
            </div>
          ) : (
            <EmptyState icon={Mail} title="No mailbox connected" description="Candidate email goes out from Vivekium until one is connected." className="py-8" />
          )}
        </Section>
      </div>
    </CompanyPage>
  );
}
