"use client";

import * as React from "react";

import { Section } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { moment } from "@/lib/demo-sim/format";
import { act, newId } from "@/lib/demo-sim/store";
import type { Consent } from "@/lib/demo-sim/types";
import { DemoPage } from "../../_components/demo-shell";
import { downloadText, useCandidate } from "../../_components/use-candidate";

// The public privacy notice in short form; the full one is on the public site.
const NOTICE = [
  ["Why your data is used", "To match your profile to roles, administer the assessment, prepare a V-HINT Analysis, support the company's decision and send you updates about your applications."],
  ["AI and human decisions", "AI helps to read, match and draft. It does not make the final decision. A person at the company reviews the evidence and decides."],
  ["Who sees it", "The company whose role you applied to, and service providers who help run the product under contract. Personal data is never sold."],
  ["How long it is kept", "Only for the stated purpose, a company's documented retention setting or a legal requirement. After that it is deleted or cannot be linked to you again."],
  ["Your rights", "Under the Digital Personal Data Protection Act, 2023 you may ask for a summary of your data, correction, erasure, to withdraw consent, to raise a grievance and to nominate someone to act for you."],
] as const;

const TOPICS = ["Correct my data", "Erase some of my data", "Question about consent", "Grievance"];

export default function PrivacyPage() {
  const { candidate, state } = useCandidate();
  const { toast } = useToast();

  const download = () => {
    const mine = state.applications.filter((a) => a.candidateId === candidate.id);
    downloadText(
      "my-vivekium-data.json",
      JSON.stringify({ profile: candidate.profile, applications: mine.map(({ jobId, stage, outcome, appliedAt, history }) => ({ jobId, stage, outcome, appliedAt, history })), consents: state.consents }, null, 2),
    );
    toast({ title: "Your data is in your downloads" });
  };

  return (
    <DemoPage title="Privacy and consent" description="What is held about you, what you agreed to, and how to change it.">
      <div className="mx-auto max-w-4xl space-y-6">
        <Section title="Privacy notice" description="In plain words, under India's Digital Personal Data Protection Act, 2023.">
          <dl className="space-y-5">
            {NOTICE.map(([title, body]) => (
              <div key={title}>
                <dt className="font-semibold">{title}</dt>
                <dd className="mt-1 max-w-prose text-sm leading-6">{body}</dd>
              </div>
            ))}
          </dl>
        </Section>

        <Section title="Your consents" description="Each one is recorded separately. You can withdraw or give it again at any time.">
          <ul className="divide-y divide-border">
            {state.consents.map((consent) => (
              <ConsentRow key={consent.key} consent={consent} />
            ))}
          </ul>
        </Section>

        <Section title="A copy of your data" description="Your profile, applications and consents in one file.">
          <Button variant="outline" onClick={download}>Download my data</Button>
        </Section>

        <NomineeForm />
        <GrievanceForm />
      </div>
    </DemoPage>
  );
}

function ConsentRow({ consent }: { consent: Consent }) {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState(false);
  const latest = consent.history.at(-1);

  const change = async () => {
    setBusy(true);
    await act((draft) => {
      const row = draft.consents.find((item) => item.key === consent.key);
      if (!row) return;
      row.given = !consent.given;
      row.history.push({ given: row.given, at: new Date().toISOString() });
    });
    setBusy(false);
    toast({ title: consent.given ? "Consent withdrawn" : "Consent given" });
  };

  return (
    <li className="space-y-3 py-5 first:pt-0 last:pb-0">
      <p className="max-w-prose text-sm leading-6">{consent.text}</p>
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <Badge variant={consent.given ? "brand" : "muted"}>{consent.given ? "Given" : "Withdrawn"}</Badge>
        {latest ? <span>Since {moment(latest.at)}</span> : null}
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void change()} aria-label={`${consent.given ? "Withdraw" : "Give"} consent: ${consent.text}`}>
          {consent.given ? "Withdraw" : "Give consent"}
        </Button>
      </div>
      {consent.required && !consent.given ? <p className="text-sm font-medium">New applications need this consent. Your past applications are not affected.</p> : null}
      {consent.history.length > 1 ? (
        <details className="text-sm">
          <summary className="cursor-pointer font-medium">History</summary>
          <ul className="mt-2 space-y-1">
            {consent.history.map((event, index) => (
              <li key={index}>{event.given ? "Given" : "Withdrawn"} on {moment(event.at)}</li>
            ))}
          </ul>
        </details>
      ) : null}
    </li>
  );
}

function NomineeForm() {
  const { state } = useCandidate();
  const { toast } = useToast();
  const [value, setValue] = React.useState(state.candidateSettings.nominee);
  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    await act((draft) => {
      draft.candidateSettings.nominee = value.trim();
    });
    toast({ title: value.trim() ? "Nominee saved" : "Nominee removed" });
  };
  return (
    <Section title="Nominate someone" description="The person who may use your data rights if you no longer can.">
      <form onSubmit={save} className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <FormField label="Nominee's name" htmlFor="nominee" className="flex-1">
          <Input id="nominee" value={value} maxLength={120} onChange={(event) => setValue(event.target.value)} />
        </FormField>
        <Button type="submit" variant="outline" disabled={value.trim() === state.candidateSettings.nominee}>Save nominee</Button>
      </form>
    </Section>
  );
}

function GrievanceForm() {
  const { state } = useCandidate();
  const { toast } = useToast();
  const [topic, setTopic] = React.useState(TOPICS[0]);
  const [body, setBody] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!body.trim()) {
      setError("Tell us what you would like us to do.");
      return;
    }
    setBusy(true);
    await act((draft) => {
      draft.grievances.unshift({ id: newId("g"), topic, body: body.trim(), at: new Date().toISOString() });
    });
    setBody("");
    setBusy(false);
    toast({ title: "Request recorded in the demo", description: "In the product this reaches the data protection team." });
  };

  return (
    <Section title="Make a data request" description="We aim to acknowledge a request within 7 days and answer it in full within 30 days.">
      <form onSubmit={send} noValidate className="space-y-4">
        <FormField label="What is it about?" htmlFor="request-topic">
          <TopicSelect id="request-topic" value={topic} onChange={setTopic} />
        </FormField>
        <FormField label="Your request" htmlFor="request-body" required error={error}>
          <Textarea id="request-body" rows={4} maxLength={2000} value={body} onChange={(event) => { setBody(event.target.value); setError(null); }} />
        </FormField>
        <Button type="submit" disabled={busy}>{busy ? "Sending" : "Send request"}</Button>
      </form>
      {state.grievances.length ? (
        <ul className="mt-6 space-y-3 border-t border-border pt-5 text-sm" aria-label="Your requests">
          {state.grievances.map((item) => (
            <li key={item.id}>
              <p className="font-semibold">{item.topic}, received {moment(item.at)}</p>
              <p className="mt-1 whitespace-pre-line">{item.body}</p>
            </li>
          ))}
        </ul>
      ) : null}
    </Section>
  );
}

function TopicSelect({ id, value, onChange }: { id: string; value: string; onChange: (value: string) => void }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id}><SelectValue /></SelectTrigger>
      <SelectContent>
        {TOPICS.map((item) => <SelectItem key={item} value={item}>{item}</SelectItem>)}
      </SelectContent>
    </Select>
  );
}
