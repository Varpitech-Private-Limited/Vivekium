"use client";

import Link from "next/link";

import { DetailItem, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { act } from "@/lib/demo-sim/store";
import { findStaff, syncPersona, titleOf } from "@/lib/demo-sim/workspace";
import { DemoPage } from "../../_components/demo-shell";
import { RecordEditor } from "../../_components/record-editor";
import { ThemeCard } from "../../_components/theme-card";
import { useWorkspace } from "../../_components/workspace";

export default function CompanySettingsPage() {
  const { me } = useWorkspace();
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
        <Section title="Sign-in and role" description="Your sign-in address stays the same. Someone above your level changes your role, from the Hiring Team page.">
          <dl className="grid gap-4 sm:grid-cols-2">
            <DetailItem label="Email">{me.email}</DetailItem>
            <DetailItem label="Role">{titleOf(me)}</DetailItem>
          </dl>
        </Section>
        <Section
          title="Your mailbox"
          description="Connect the Google or Microsoft mailbox you send candidate email from."
          actions={<Button asChild size="sm" variant="outline"><Link href="/demo-sim/company/settings/email">Manage your mailbox</Link></Button>}
        >
          <p className="break-words text-sm">{me.mailbox ? `Connected: ${me.mailbox.email}` : "No mailbox connected. Your candidate email goes out from Vivekium under your company's name."}</p>
        </Section>
        <ThemeCard />
      </div>
    </DemoPage>
  );
}
