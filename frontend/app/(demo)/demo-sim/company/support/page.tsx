"use client";

import * as React from "react";
import { Plus } from "lucide-react";

import { Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { openSupport, type StaffMember } from "@/lib/demo-sim/workspace";
import { SupportDesk } from "../../_components/support-desk";
import { CompanyPage, useRun, useWorkspace } from "../../_components/workspace";

function NewConversation({ me, onDone }: { me: StaffMember; onDone: (id: string | null) => void }) {
  const { busy, run } = useRun();
  const [subject, setSubject] = React.useState("");
  const [body, setBody] = React.useState("");
  const [checked, setChecked] = React.useState(false);

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!subject.trim() || !body.trim()) return;
    let id: string | null = null;
    const sent = await run(
      (draft) => {
        id = openSupport(draft, me.id, subject, body);
      },
      { title: "Sent", description: "In this demo you can answer it yourself from the Provider portal." },
    );
    if (sent) onDone(id);
  };

  return (
    <Section title="New conversation" description="Tell us what is happening and what you expected instead. Please do not include a candidate's personal details here.">
      <form onSubmit={send} noValidate className="space-y-4">
        <FormField label="Subject" htmlFor="support-subject" required error={checked && !subject.trim() ? "Enter a subject." : null}>
          <Input id="support-subject" maxLength={200} value={subject} onChange={(event) => setSubject(event.target.value)} />
        </FormField>
        <FormField label="What is happening?" htmlFor="support-body" required error={checked && !body.trim() ? "Write your message." : null}>
          <Textarea id="support-body" rows={7} value={body} onChange={(event) => setBody(event.target.value)} />
        </FormField>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy}>{busy ? "Sending" : "Send"}</Button>
          <Button type="button" variant="outline" disabled={busy} onClick={() => onDone(null)}>Cancel</Button>
        </div>
      </form>
    </Section>
  );
}

export default function CompanySupportPage() {
  const { state, me } = useWorkspace();
  const [openId, setOpenId] = React.useState<string | null>(null);
  const [writing, setWriting] = React.useState(false);
  if (!me) return null;

  const done = (id: string | null) => {
    setWriting(false);
    if (id) setOpenId(id);
  };

  return (
    <CompanyPage
      title="Support"
      needs={["open_support_threads"]}
      description="Questions about your account, your billing, or anything that is not working. Vivekium replies here."
      actions={<Button onClick={() => setWriting(true)}><Plus aria-hidden="true" /> New conversation</Button>}
    >
      <SupportDesk
        threads={state.supportThreads.filter((thread) => thread.companyId === me.companyId)}
        side="customer"
        name={me.name}
        openId={writing ? null : openId}
        onOpen={done}
        composer={writing ? <NewConversation me={me} onDone={done} /> : undefined}
        empty="You have not started a conversation yet."
      />
    </CompanyPage>
  );
}
