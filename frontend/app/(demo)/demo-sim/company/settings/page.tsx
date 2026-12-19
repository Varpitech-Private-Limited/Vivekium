"use client";

import Link from "next/link";

import { DetailItem, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { act } from "@/lib/demo-sim/store";
import { findStaff, syncPersona } from "@/lib/demo-sim/workspace";
import { COMPANY_ROLE_LABELS } from "@/lib/staff-roles";
import { DemoPage } from "../../_components/demo-shell";
import { RecordEditor } from "../../_components/record-editor";
import { ThemeCard } from "../../_components/theme-card";
import { useWorkspace } from "../../_components/workspace";

export default function CompanySettingsPage() {
  const { me, workspace } = useWorkspace();
  if (!me) return null;
  return (
    <DemoPage title="Settings" description="Your account details and how the product looks.">
      <div className="mx-auto max-w-3xl space-y-6">
        <RecordEditor
          title="Account"
          fields={[
            { key: "name", label: "Name", required: true },
            { key: "phone", label: "Phone", type: "tel", hint: "Optional." },
          ]}
          rows={[{ name: me.name, phone: me.phone }]}
          onSave={([row]) =>
            act((draft) => {
              const member = findStaff(draft, me.id);
              if (!member) return;
              Object.assign(member, { name: row.name.trim(), phone: row.phone.trim() });
              syncPersona(draft, member);
            })
          }
        />
        <Section title="Sign-in and role" description="Your sign-in address stays the same. Someone above your level changes your role, from the Staff page.">
          <dl className="grid gap-4 sm:grid-cols-2">
            <DetailItem label="Email">{me.email}</DetailItem>
            <DetailItem label="Role">{COMPANY_ROLE_LABELS[me.role]}</DetailItem>
          </dl>
        </Section>
        <Section
          title="Company email"
          description="Connect your own hiring address so candidate email comes from your company."
          actions={<Button asChild size="sm" variant="outline"><Link href="/demo-sim/company/settings/email">Set up company email</Link></Button>}
        >
          <p className="break-words text-sm">{workspace?.mailbox ? `Connected: ${workspace.mailbox.email}` : "No mailbox connected. Candidate email goes out from Vivekium."}</p>
        </Section>
        <ThemeCard />
      </div>
    </DemoPage>
  );
}
