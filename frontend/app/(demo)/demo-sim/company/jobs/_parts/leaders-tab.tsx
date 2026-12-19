"use client";

// Hear the leaders, set the results: the Leaders tab of one job, with the same
// steps and words as the product's `components/job-leaders.tsx`.
import * as React from "react";
import Link from "next/link";
import { AlertTriangle, Check, MailPlus, Users } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { EmptyState, InlineError, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { day } from "@/lib/demo-sim/format";
import { confirmRole, editBrief, inviteLeader, passDueDate, remindLeader, resendLeader, revokeLeader, setDueDate } from "@/lib/demo-sim/hiring";
import { LEADER_TYPES, leaderStatus, missingForConfirm, notUsed, REQUIRED_TOPICS, TOPIC_LABELS, TOPICS, type LeaderInvite, type LeaderType, type RoleBrief, type Topic } from "@/lib/demo-sim/leader-brief";
import { cn } from "@/lib/utils";
import { endOfDay, SELECT, useAction } from "./use-action";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const BADGES = { Submitted: "default", Overdue: "destructive", Invited: "outline", Opened: "outline", Withdrawn: "outline" } as const;

export function LeadersTab({ jobId, invites, brief, mayManage }: { jobId: string; invites: LeaderInvite[]; brief: RoleBrief; mayManage: boolean }) {
  const open = !brief.confirmedAt;
  return (
    <div className="space-y-6">
      <Section
        title="Hear the leaders"
        description="Ask the people this role answers to what the business needs and what the role will be judged on. Each gets a private link by email and needs no password."
        contentClassName="space-y-6 text-sm"
      >
        {open && mayManage ? <InviteForm jobId={jobId} /> : null}
        {open ? <ReadOnlyNotice canEdit={mayManage} resource="who is asked about this role" /> : null}
        {invites.length === 0 ? (
          <EmptyState icon={Users} title="No leader is invited" description={open ? "Invite the leaders this role answers to." : "This role was confirmed without them."} />
        ) : (
          <ul aria-label="Invited leaders" className="divide-y divide-border">
            {invites.map((invite) => <InviteRow key={invite.id} jobId={jobId} invite={invite} editable={open && mayManage} open={open} />)}
          </ul>
        )}
      </Section>
      {/* A new version is a new text to edit, so the drafts start again from it. */}
      <BriefCard key={brief.version} jobId={jobId} brief={brief} mayManage={mayManage} waiting={invites.filter((invite) => !invite.submittedAt && !invite.revokedAt).length} />
    </div>
  );
}

function InviteForm({ jobId }: { jobId: string }) {
  const { busy, error, run } = useAction();
  const [type, setType] = React.useState<LeaderType>("hiring_manager");
  const [name, setName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [due, setDue] = React.useState("");
  const [checked, setChecked] = React.useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!name.trim() || !EMAIL.test(email.trim())) return;
    const sent = await run("invite", `${name.trim()} is invited`, (draft) => inviteLeader(draft, jobId, { type, name, email, dueAt: due ? endOfDay(due) : undefined }));
    if (!sent) return;
    setName("");
    setEmail("");
    setDue("");
    setChecked(false);
  };

  return (
    <form aria-label="Invite a leader" noValidate onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Leader" htmlFor="leader-type" required>
          <select id="leader-type" className={SELECT} value={type} onChange={(event) => setType(event.target.value as LeaderType)}>
            {Object.entries(LEADER_TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </FormField>
        <FormField label="Name" htmlFor="leader-name" required error={checked && !name.trim() ? "Enter a name." : null}>
          <Input id="leader-name" maxLength={200} value={name} onChange={(event) => setName(event.target.value)} />
        </FormField>
        <FormField label="Work email" htmlFor="leader-email" required hint="Please keep it fictional. Nothing is sent." error={checked && !EMAIL.test(email.trim()) ? "Enter a valid email address." : null}>
          <Input id="leader-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
        </FormField>
        <FormField label="Answer by" htmlFor="leader-due" hint="Leave empty to give them a week.">
          <Input id="leader-due" type="date" value={due} onChange={(event) => setDue(event.target.value)} />
        </FormField>
      </div>
      <InlineError>{error}</InlineError>
      <Button type="submit" disabled={busy !== null}><MailPlus aria-hidden="true" /> {busy ? "Inviting" : "Invite leader"}</Button>
    </form>
  );
}

function InviteRow({ jobId, invite, editable, open }: { jobId: string; invite: LeaderInvite; editable: boolean; open: boolean }) {
  const { busy, error, run } = useAction();
  const status = leaderStatus(invite);
  const waiting = !invite.submittedAt && !invite.revokedAt;
  return (
    <li className="space-y-3 py-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0 space-y-1">
          <p className="font-medium">{invite.name}, {LEADER_TYPES[invite.type]}</p>
          <p className="break-all">{invite.email}</p>
          <p>
            {invite.submittedAt ? `Answered on ${day(invite.submittedAt)}` : `Due by ${day(invite.dueAt)}`}
            {invite.remindedAt && waiting ? `, reminded on ${day(invite.remindedAt)}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={BADGES[status]}>{status}</Badge>
          {editable && !invite.revokedAt ? (
            <>
              {waiting ? (
                <Input
                  type="date"
                  aria-label={`Due date for ${invite.name}`}
                  className="h-9 w-40"
                  // en-CA writes YYYY-MM-DD, in the day this person sees.
                  value={new Date(invite.dueAt).toLocaleDateString("en-CA")}
                  disabled={busy !== null}
                  onChange={(event) => {
                    const { value } = event.target;
                    if (value) void run("due", "Due date changed", (draft) => setDueDate(draft, jobId, invite.id, endOfDay(value)));
                  }}
                />
              ) : null}
              <Button size="sm" variant="outline" disabled={busy !== null} aria-label={`Resend the link to ${invite.name}`} onClick={() => void run("resend", "A new link is in their inbox", (draft) => resendLeader(draft, jobId, invite.id))}>
                Resend
              </Button>
              <ConfirmButton
                size="sm"
                variant="outline"
                disabled={busy !== null}
                aria-label={`Withdraw the invitation to ${invite.name}`}
                title={`Withdraw the invitation to ${invite.name}?`}
                description="Their link stops working and anything they said leaves the role brief. You can invite them again."
                confirmLabel="Withdraw"
                onConfirm={() => void run("revoke", "Invitation withdrawn", (draft) => revokeLeader(draft, jobId, invite.id))}
              >
                Withdraw
              </ConfirmButton>
            </>
          ) : null}
        </div>
      </div>
      <InlineError>{error}</InlineError>
      {open && !invite.revokedAt ? (
        <fieldset disabled={busy !== null} className="rounded-lg border border-dashed border-input p-3">
          <legend className="px-1 text-sm font-medium">Demo controls for {invite.name}</legend>
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm" variant="outline">
              <Link href={`/demo-sim/leader/${invite.token}`}>Open their form<span className="sr-only"> as {invite.name}</span></Link>
            </Button>
            {waiting && editable ? (
              <>
                <Button size="sm" variant="outline" aria-label={`Send the nightly reminder to ${invite.name}`} onClick={() => void run("remind", "Reminder sent", (draft) => remindLeader(draft, jobId, invite.id))}>
                  Send the nightly reminder
                </Button>
                {status === "Overdue" ? null : (
                  <Button size="sm" variant="outline" aria-label={`Let the due date pass for ${invite.name}`} onClick={() => void run("late", "The due date has passed", (draft) => passDueDate(draft, jobId, invite.id))}>
                    Let the due date pass
                  </Button>
                )}
              </>
            ) : null}
          </div>
        </fieldset>
      ) : null}
    </li>
  );
}

function BriefCard({ jobId, brief, mayManage, waiting }: { jobId: string; brief: RoleBrief; mayManage: boolean; waiting: number }) {
  const { busy, error, run } = useAction();
  const [drafts, setDrafts] = React.useState<Partial<Record<Topic, string>>>({});
  const editable = mayManage && !brief.confirmedAt;
  const changed = TOPICS.filter((topic) => drafts[topic] !== undefined && drafts[topic] !== brief.topics[topic].text);
  const missing = missingForConfirm(brief);

  return (
    <Section
      title="Set the results"
      description="What this role is for and what it will be judged on. The assessment questions are written from what you confirm here."
      contentClassName="space-y-6 text-sm"
    >
      {brief.confirmedAt ? (
        <p role="status" className="flex items-start gap-2 font-medium">
          <Check className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
          <span>{brief.confirmedBy ? `${brief.confirmedBy} confirmed this role on ${day(brief.confirmedAt)}.` : "This job was already live, so its role counts as confirmed."}</span>
        </p>
      ) : (
        <p role="status">Nothing about this job can reach a candidate until the role is confirmed.</p>
      )}
      {brief.confirmedAt ? null : <ReadOnlyNotice canEdit={mayManage} resource="the role brief" />}

      {TOPICS.map((topic) => {
        const { text, edited, said } = brief.topics[topic];
        const label = TOPIC_LABELS[topic];
        const conflicts = brief.conflicts.filter((conflict) => conflict.topic === topic);
        const left = notUsed(text);
        const id = `brief-${topic}`;
        return (
          <section key={topic} aria-labelledby={id} className={cn("space-y-3 rounded-xl border p-4", conflicts.length ? "border-destructive/60" : "border-border")}>
            <h3 id={id} className="font-semibold">
              {label}
              {REQUIRED_TOPICS.includes(topic) ? <span className="font-normal"> (needed)</span> : null}
            </h3>
            {conflicts.map((conflict, index) => (
              <div key={index} role="group" aria-label={`Disagreement on ${label}`}>
                <p className="flex items-center gap-2 font-medium">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-destructive" aria-hidden="true" />
                  The leaders disagree. Decide what this role will work to.
                </p>
                <ul className="mt-2 grid gap-3 sm:grid-cols-2">
                  {conflict.statements.map((statement) => (
                    <li key={statement.inviteId} className="space-y-2 rounded-lg bg-secondary p-3">
                      <p className="font-medium">{statement.name}, {LEADER_TYPES[statement.type]}</p>
                      <p className="whitespace-pre-line">{statement.text}</p>
                      {editable ? (
                        <Button size="sm" variant="outline" aria-label={`Use ${statement.name}'s answer on ${label}`} onClick={() => setDrafts({ ...drafts, [topic]: statement.text })}>
                          Use this
                        </Button>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
            {editable ? (
              <Textarea aria-labelledby={id} rows={4} maxLength={4000} placeholder="One point on each line" value={drafts[topic] ?? text} onChange={(event) => setDrafts({ ...drafts, [topic]: event.target.value })} />
            ) : (
              <p className="whitespace-pre-line">{text || "Nothing written."}</p>
            )}
            {said.length ? (
              <details>
                <summary className="cursor-pointer rounded font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">Who said what{edited ? " (your team edited this)" : ""}</summary>
                <dl className="mt-2 space-y-2">
                  {said.map((item) => (
                    <div key={item.inviteId}>
                      <dt className="font-medium">{item.name}, {LEADER_TYPES[item.type]}</dt>
                      <dd className="whitespace-pre-line">{item.text}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            ) : null}
            {left.length ? (
              <div>
                <p className="font-medium">The assessment will not use</p>
                <ul className="mt-1 list-disc space-y-1 pl-5">{left.map((line) => <li key={line.text}>{line.text}. {line.reason}</li>)}</ul>
              </div>
            ) : null}
          </section>
        );
      })}

      <InlineError>{error}</InlineError>
      {editable ? (
        <div className="space-y-3">
          {missing.length ? (
            <div>
              <p className="font-medium">Before you can confirm the role:</p>
              <ul className="mt-1 list-disc pl-5">{missing.map((step) => <li key={step}>{step}</li>)}</ul>
            </div>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={busy !== null || changed.length === 0}
              onClick={() => void run("save", "Brief saved", (draft) => editBrief(draft, jobId, brief.version, Object.fromEntries(changed.map((topic) => [topic, drafts[topic]]))))}
            >
              {busy === "save" ? "Saving" : "Save brief"}
            </Button>
            <ConfirmButton
              destructive={false}
              disabled={busy !== null || changed.length > 0 || missing.length > 0}
              title="Confirm the role?"
              description={`Nothing about this job reaches candidates before you confirm. Confirming closes the leaders' answers and this brief to changes, and lets your team publish the job and invite people. It cannot be undone.${waiting ? ` ${waiting === 1 ? "One invited leader has" : `${waiting} invited leaders have`} not answered yet.` : ""}`}
              confirmLabel="Confirm the role"
              onConfirm={() => void run("confirm", "The role is confirmed", (draft) => confirmRole(draft, jobId, brief.version))}
            >
              {busy === "confirm" ? "Confirming" : "Confirm the role"}
            </ConfirmButton>
          </div>
          {changed.length ? <p>Save the brief before confirming the role.</p> : null}
        </div>
      ) : null}
    </Section>
  );
}
