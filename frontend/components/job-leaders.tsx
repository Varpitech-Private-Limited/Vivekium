"use client";

// Hear the leaders, set the results: the Leaders tab of one job.
//
// The server owns every rule here. It says who has answered, where the leaders
// disagree, what is still missing and whether the role is confirmed; this
// screen shows it and sends back what a person decided. A topic the leaders
// disagree on arrives EMPTY with both answers beside it, because choosing one
// is the company's decision and never the screen's.

import * as React from "react";
import { AlertTriangle, Check, Loader2, MailPlus, Users } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { REASON_WORDS } from "@/components/leadership-intelligence";
import {
  EmptyState,
  ErrorState,
  Field,
  InlineError,
  LoadingRows,
} from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { apiGet, apiPatch, apiPost, apiPut } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";
import { cn } from "@/lib/utils";

export interface Said {
  name: string;
  leader_type_label: string;
  text: string;
}

export interface LeaderInvite {
  id: string;
  leader_type: string;
  leader_type_label: string;
  name: string;
  email: string;
  status: "invited" | "opened" | "submitted" | "overdue" | "revoked";
  due_at: string;
  submitted_at: string | null;
  last_reminded_at: string | null;
}

export interface BriefTopic {
  topic: string;
  label: string;
  text: string;
  edited: boolean;
  required: boolean;
  said: Said[];
  not_used: { text: string; reason: string }[];
}

export interface RoleBrief {
  version: number;
  topics: BriefTopic[];
  conflicts: { topic: string; label: string; kind: string; statements: Said[] }[];
  missing: string[];
  confirmed: boolean;
  confirmed_at: string | null;
  confirmed_by: string | null;
  note: string | null;
}

export interface JobLeaders {
  invites: LeaderInvite[];
  brief: RoleBrief;
}

const LEADER_TYPES = [
  ["hiring_manager", "Hiring Manager"],
  ["functional_head", "Functional Head"],
  ["cxo", "CXO"],
  ["ceo", "CEO"],
  ["md", "MD"],
] as const;

const STATUS_WORDS: Record<LeaderInvite["status"], string> = {
  invited: "Invited",
  opened: "Opened",
  submitted: "Submitted",
  overdue: "Overdue",
  revoked: "Withdrawn",
};

const SELECT_CLASS =
  "flex h-10 w-full rounded-lg border border-input bg-surface px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function day(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/** The end of a chosen day where this person is, as the server stores it. */
function endOfDay(date: string): string {
  return new Date(`${date}T23:59:59`).toISOString();
}

/** The calendar day a stored deadline falls on where this person is. */
function localDate(value: string): string {
  const at = new Date(value);
  return [at.getFullYear(), at.getMonth() + 1, at.getDate()]
    .map((part) => String(part).padStart(2, "0"))
    .join("-");
}

/** Saves on leaving the field: a date is typed in three parts, and each part
 *  already reads as a whole date. */
function DueDateInput({
  invite,
  disabled,
  onChange,
}: {
  invite: LeaderInvite;
  disabled: boolean;
  onChange: (date: string) => void;
}) {
  const saved = localDate(invite.due_at);
  const [value, setValue] = React.useState(saved);
  return (
    <Input
      type="date"
      aria-label={`Due date for ${invite.name}`}
      className="h-9 w-40"
      value={value}
      disabled={disabled}
      onChange={(event) => setValue(event.target.value)}
      onBlur={() => {
        if (!value) setValue(saved);
        else if (value !== saved) onChange(value);
      }}
    />
  );
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : "That did not work. Please try again.";
}

export function JobLeadersPanel({
  jobId,
  onConfirmed,
  className,
}: {
  jobId: string;
  /** The publish checklist waits for this, so the page re-reads it. */
  onConfirmed?: () => void;
  className?: string;
}) {
  const { can } = usePermissions();
  const [view, setView] = React.useState<JobLeaders | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      setView(await apiGet<JobLeaders>(`/jobs/${jobId}/leaders`));
    } catch (error) {
      setLoadError(message(error));
    }
  }, [jobId]);

  React.useEffect(() => {
    void load();
  }, [load]);

  if (loadError) {
    return (
      <ErrorState
        className={className}
        title="The leaders could not be loaded"
        description={loadError}
        action={
          <Button variant="outline" onClick={() => void load()}>
            Try again
          </Button>
        }
      />
    );
  }
  if (!view) return <LoadingRows className={className} label="Loading the leaders" />;

  return (
    <div className={cn("space-y-6", className)}>
      <LeadersCard
        jobId={jobId}
        view={view}
        onChange={setView}
        canInvite={can(CAP.inviteJobLeaders)}
      />
      <RoleBriefCard
        // A new version is a new text to edit: the drafts start from it.
        key={view.brief.version}
        jobId={jobId}
        brief={view.brief}
        waiting={view.invites.filter((i) => !["submitted", "revoked"].includes(i.status)).length}
        canConfirm={can(CAP.confirmRoleBrief)}
        onChange={(next) => {
          setView(next);
          if (next.brief.confirmed) onConfirmed?.();
        }}
        onReload={() => void load()}
      />
    </div>
  );
}

// ── The leaders ─────────────────────────────────────────────────────────────

function LeadersCard({
  jobId,
  view,
  onChange,
  canInvite,
}: {
  jobId: string;
  view: JobLeaders;
  onChange: (next: JobLeaders) => void;
  canInvite: boolean;
}) {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const open = !view.brief.confirmed;

  const act = async (key: string, done: string, run: () => Promise<JobLeaders>) => {
    setBusy(key);
    setError(null);
    try {
      onChange(await run());
      toast({ title: done });
      return true;
    } catch (caught) {
      setError(message(caught));
      return false;
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Hear the leaders</CardTitle>
        <CardDescription>
          Ask the people this role answers to what the business needs and what the role will be
          judged on. Each gets a private link by email and needs no password.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6 text-sm">
        {open && canInvite ? (
          <InviteForm
            busy={busy === "invite"}
            onInvite={(body) =>
              act("invite", `${body.name} is invited`, () =>
                apiPost<JobLeaders>(`/jobs/${jobId}/leaders`, body)
              )
            }
          />
        ) : null}
        {open ? (
          <ReadOnlyNotice canEdit={canInvite} resource="who is asked about this role" />
        ) : null}
        <InlineError>{error}</InlineError>

        {view.invites.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No leader is invited"
            description={
              open ? "Invite the leaders this role answers to." : "This role was confirmed without them."
            }
          />
        ) : (
          <ul aria-label="Invited leaders" className="divide-y divide-border">
            {view.invites.map((invite) => (
              <li
                key={invite.id}
                className="flex flex-col gap-3 py-4 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="min-w-0 space-y-1">
                  <p className="font-medium">
                    {invite.name}, {invite.leader_type_label}
                  </p>
                  <p className="break-all">{invite.email}</p>
                  <p>
                    {invite.submitted_at
                      ? `Answered on ${day(invite.submitted_at)}`
                      : `Due by ${day(invite.due_at)}`}
                    {invite.last_reminded_at && !invite.submitted_at
                      ? `, reminded on ${day(invite.last_reminded_at)}`
                      : ""}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge
                    variant={
                      invite.status === "submitted"
                        ? "default"
                        : invite.status === "overdue"
                          ? "destructive"
                          : "outline"
                    }
                  >
                    {STATUS_WORDS[invite.status]}
                  </Badge>
                  {open && canInvite && invite.status !== "revoked" ? (
                    <>
                      {invite.status !== "submitted" ? (
                        <DueDateInput
                          key={invite.due_at}
                          invite={invite}
                          disabled={busy !== null}
                          onChange={(value) =>
                            void act(invite.id, "Due date changed", () =>
                              apiPatch<JobLeaders>(`/jobs/${jobId}/leaders/${invite.id}`, {
                                due_at: endOfDay(value),
                              })
                            )
                          }
                        />
                      ) : null}
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busy !== null}
                        aria-label={`Resend the link to ${invite.name}`}
                        onClick={() =>
                          void act(invite.id, "A new link is on its way", () =>
                            apiPost<JobLeaders>(`/jobs/${jobId}/leaders/${invite.id}/resend`)
                          )
                        }
                      >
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
                        onConfirm={() =>
                          void act(invite.id, "Invitation withdrawn", () =>
                            apiPost<JobLeaders>(`/jobs/${jobId}/leaders/${invite.id}/revoke`)
                          )
                        }
                      >
                        Withdraw
                      </ConfirmButton>
                    </>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

interface InviteBody {
  leader_type: string;
  name: string;
  email: string;
  due_at?: string;
}

function InviteForm({
  busy,
  onInvite,
}: {
  busy: boolean;
  onInvite: (body: InviteBody) => Promise<boolean>;
}) {
  const [type, setType] = React.useState<string>(LEADER_TYPES[0][0]);
  const [name, setName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [due, setDue] = React.useState("");

  return (
    <form
      aria-label="Invite a leader"
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        void onInvite({
          leader_type: type,
          name: name.trim(),
          email: email.trim(),
          ...(due ? { due_at: endOfDay(due) } : {}),
        }).then((sent) => {
          if (!sent) return;
          setName("");
          setEmail("");
        });
      }}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Leader" htmlFor="leader-type" required>
          <select
            id="leader-type"
            className={SELECT_CLASS}
            value={type}
            onChange={(event) => setType(event.target.value)}
          >
            {LEADER_TYPES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Name" htmlFor="leader-name" required>
          <Input
            id="leader-name"
            required
            maxLength={200}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </Field>
        <Field label="Work email" htmlFor="leader-email" required>
          <Input
            id="leader-email"
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </Field>
        <Field label="Answer by" htmlFor="leader-due" hint="Leave empty to give them a week.">
          <Input
            id="leader-due"
            type="date"
            value={due}
            onChange={(event) => setDue(event.target.value)}
          />
        </Field>
      </div>
      <Button type="submit" disabled={busy} className="gap-1.5">
        {busy ? (
          <Loader2 className="h-4 w-4 motion-safe:animate-spin" aria-hidden="true" />
        ) : (
          <MailPlus className="h-4 w-4" aria-hidden="true" />
        )}
        {busy ? "Inviting" : "Invite leader"}
      </Button>
    </form>
  );
}

// ── The role brief ──────────────────────────────────────────────────────────

function RoleBriefCard({
  jobId,
  brief,
  waiting,
  canConfirm,
  onChange,
  onReload,
}: {
  jobId: string;
  brief: RoleBrief;
  /** Invited leaders who have not answered. */
  waiting: number;
  canConfirm: boolean;
  onChange: (next: JobLeaders) => void;
  onReload: () => void;
}) {
  const { toast } = useToast();
  const [drafts, setDrafts] = React.useState<Record<string, string>>({});
  const [busy, setBusy] = React.useState<"save" | "confirm" | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const editable = canConfirm && !brief.confirmed;
  const changed = brief.topics.filter(
    (t) => drafts[t.topic] !== undefined && drafts[t.topic] !== t.text
  );

  const send = async (kind: "save" | "confirm", run: () => Promise<JobLeaders>, done: string) => {
    setBusy(kind);
    setError(null);
    try {
      onChange(await run());
      toast({ title: done });
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Set the results</CardTitle>
        <CardDescription>
          What this role is for and what it will be judged on. The assessment questions are
          written from what you confirm here.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6 text-sm">
        {brief.confirmed ? (
          <p role="status" className="flex items-start gap-2 font-medium">
            <Check className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
            <span>
              {brief.confirmed_by && brief.confirmed_at
                ? `${brief.confirmed_by} confirmed this role on ${day(brief.confirmed_at)}.`
                : "This job was already live, so its role counts as confirmed."}
            </span>
          </p>
        ) : (
          <p role="status">
            Nothing about this job can reach a candidate until the role is confirmed.
          </p>
        )}
        {!brief.confirmed ? (
          <ReadOnlyNotice canEdit={canConfirm} resource="the role brief" />
        ) : null}

        {brief.topics.map((topic) => {
          const conflicts = brief.conflicts.filter((c) => c.topic === topic.topic);
          const id = `brief-${topic.topic}`;
          const value = drafts[topic.topic] ?? topic.text;
          return (
            <section
              key={topic.topic}
              aria-labelledby={`${id}-heading`}
              className={cn(
                "space-y-3 rounded-xl border p-4",
                conflicts.length ? "border-destructive/60" : "border-border"
              )}
            >
              <h4 id={`${id}-heading`} className="font-semibold">
                {topic.label}
                {topic.required ? <span className="font-normal"> (needed)</span> : null}
              </h4>

              {conflicts.map((conflict, index) => (
                <div key={index} role="group" aria-label={`Disagreement on ${topic.label}`}>
                  <p className="flex items-center gap-2 font-medium">
                    <AlertTriangle className="h-4 w-4 text-destructive" aria-hidden="true" />
                    The leaders disagree. Decide what this role will work to.
                  </p>
                  <ul className="mt-2 grid gap-3 sm:grid-cols-2">
                    {conflict.statements.map((said, position) => (
                      <li key={position} className="space-y-2 rounded-lg bg-secondary p-3">
                        <p className="font-medium">
                          {said.name}, {said.leader_type_label}
                        </p>
                        <p className="whitespace-pre-line">{said.text}</p>
                        {editable ? (
                          <Button
                            size="sm"
                            variant="outline"
                            aria-label={`Use ${said.name}'s answer on ${topic.label}`}
                            onClick={() =>
                              setDrafts((all) => ({ ...all, [topic.topic]: said.text }))
                            }
                          >
                            Use this
                          </Button>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}

              {editable ? (
                <Textarea
                  aria-labelledby={`${id}-heading`}
                  rows={4}
                  maxLength={4000}
                  value={value}
                  placeholder="One point on each line"
                  onChange={(event) =>
                    setDrafts((all) => ({ ...all, [topic.topic]: event.target.value }))
                  }
                />
              ) : (
                <p className="whitespace-pre-line">{topic.text || "Nothing written."}</p>
              )}

              {topic.said.length ? (
                <details>
                  <summary className="cursor-pointer font-medium">
                    Who said what{topic.edited ? " (your team edited this)" : ""}
                  </summary>
                  <dl className="mt-2 space-y-2">
                    {topic.said.map((said, index) => (
                      <div key={index}>
                        <dt className="font-medium">
                          {said.name}, {said.leader_type_label}
                        </dt>
                        <dd className="whitespace-pre-line">{said.text}</dd>
                      </div>
                    ))}
                  </dl>
                </details>
              ) : null}

              {topic.not_used.length ? (
                <div>
                  <p className="font-medium">The assessment will not use</p>
                  <ul className="mt-1 list-disc space-y-1 pl-5">
                    {topic.not_used.map((line, index) => (
                      <li key={index}>
                        {line.text} {REASON_WORDS[line.reason]}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </section>
          );
        })}

        {error ? (
          <div className="space-y-2">
            <InlineError>{error}</InlineError>
            <Button size="sm" variant="outline" onClick={onReload}>
              Read the latest answers
            </Button>
          </div>
        ) : null}

        {editable ? (
          <div className="space-y-3">
            {brief.missing.length ? (
              <div>
                <p className="font-medium">Before you can confirm the role:</p>
                <ul className="mt-1 list-disc pl-5">
                  {brief.missing.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                disabled={busy !== null || changed.length === 0}
                onClick={() =>
                  void send(
                    "save",
                    () =>
                      apiPut<JobLeaders>(`/jobs/${jobId}/role-brief`, {
                        version: brief.version,
                        topics: Object.fromEntries(changed.map((t) => [t.topic, drafts[t.topic]])),
                      }),
                    "Brief saved"
                  )
                }
              >
                {busy === "save" ? "Saving" : "Save brief"}
              </Button>
              <ConfirmButton
                destructive={false}
                disabled={busy !== null || changed.length > 0 || brief.missing.length > 0}
                title="Confirm the role?"
                description={
                  <>
                    Nothing about this job reaches candidates before you confirm. Confirming
                    closes the leaders&apos; answers and this brief to changes, and lets your team
                    publish the job and invite people. It cannot be undone.
                    {waiting > 0
                      ? ` ${waiting === 1 ? "One invited leader has" : `${waiting} invited leaders have`} not answered yet.`
                      : ""}
                  </>
                }
                confirmLabel="Confirm the role"
                onConfirm={() =>
                  void send(
                    "confirm",
                    () =>
                      apiPost<JobLeaders>(`/jobs/${jobId}/role-brief/confirm`, {
                        version: brief.version,
                      }),
                    "The role is confirmed"
                  )
                }
              >
                {busy === "confirm" ? "Confirming" : "Confirm the role"}
              </ConfirmButton>
            </div>
            {changed.length ? <p>Save the brief before confirming the role.</p> : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
