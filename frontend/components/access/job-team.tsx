"use client";

/**
 * Team and permissions, on a job (owner specification 2026-12-21, section 7).
 *
 * Every name, role, area, permission and refusal is the server's. The screen
 * loads a role's defaults, sends what was changed, and reads the team again.
 */
import * as React from "react";
import { Pencil, Plus, UserMinus, Users } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { EmptyState, ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import {
  byGroup,
  errorStatus,
  errorText,
  changedPermissions,
  type Colleague,
  type JobPermission,
  type JobTeam,
  type JobTeamClient,
  type JobTeamMember,
} from "@/lib/job-access";
import { PermissionSwitches } from "./permission-switches";

const SELECT = "block h-10 w-full rounded-lg border border-input bg-surface px-3 text-sm";
const LEFT = "This person is no longer on the job's team. The list below is up to date.";

function Summary({ permissions }: { permissions: JobPermission[] }) {
  return (
    <details className="text-sm">
      <summary className="cursor-pointer font-medium underline-offset-4 hover:underline">
        What they can and cannot do
      </summary>
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        {([["Can", true], ["Cannot", false]] as const).map(([title, allowed]) => {
          const groups = byGroup(permissions.filter((item) => item.allowed === allowed));
          return (
            <section key={title} aria-label={title} className="min-w-0">
              <h4 className="font-semibold">{title}</h4>
              {groups.length === 0 ? <p className="mt-1">Nothing on this job.</p> : null}
              <dl className="mt-1 space-y-2">
                {groups.map(([group, items]) => (
                  <div key={group}>
                    <dt className="text-xs font-semibold">{group}</dt>
                    <dd className="break-words">{items.map((item) => item.label).join(", ")}</dd>
                  </div>
                ))}
              </dl>
            </section>
          );
        })}
      </div>
    </details>
  );
}

/** Search the company's own people. It never creates an account. */
function ColleaguePicker({
  client,
  onPick,
}: {
  client: JobTeamClient;
  onPick: (person: Colleague) => void;
}) {
  const [query, setQuery] = React.useState("");
  const [people, setPeople] = React.useState<Colleague[] | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    const timer = window.setTimeout(
      () =>
        client.candidates(query.trim()).then(
          (found) => {
            if (!active) return;
            setPeople(found);
            setError(null);
          },
          (failure: unknown) => active && setError(errorText(failure))
        ),
      query ? 250 : 0
    );
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [client, query]);

  return (
    <div className="space-y-3">
      <FormField
        label="Colleague"
        htmlFor="job-team-search"
        hint="People who already have an account here. Invite new people on the Hiring Team page."
      >
        <Input
          id="job-team-search"
          type="search"
          autoComplete="off"
          placeholder="Search by name or email"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </FormField>
      {error ? (
        <InlineError>{error}</InlineError>
      ) : people === null ? (
        <LoadingRows rows={2} label="Loading colleagues" />
      ) : people.length === 0 ? (
        <p role="status" className="text-sm">
          {query ? "No colleague matches this search." : "Everybody in the company is already on this job."}
        </p>
      ) : (
        <ul
          aria-label="Colleagues"
          className="max-h-56 divide-y divide-border overflow-y-auto rounded-xl border border-border"
        >
          {people.map((person) => (
            <li key={person.user_id}>
              <button
                type="button"
                className="block w-full px-4 py-2.5 text-left text-sm hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                onClick={() => onPick(person)}
              >
                <span className="block font-medium">{person.name}</span>
                <span className="block break-all text-xs">
                  {[person.title, person.email].filter(Boolean).join(", ")}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function MemberDialog({
  client,
  roles,
  member,
  onClose,
  onSaved,
}: {
  client: JobTeamClient;
  roles: JobTeam["job_roles"];
  /** null adds somebody. */
  member: JobTeamMember | null;
  onClose: () => void;
  onSaved: (notice: string) => void;
}) {
  const [person, setPerson] = React.useState<{ user_id: string; name: string } | null>(member);
  const [role, setRole] = React.useState(member?.job_role ?? "");
  const [loaded, setLoaded] = React.useState<JobPermission[] | null>(member?.permissions ?? null);
  const [draft, setDraft] = React.useState<Record<string, boolean>>({});
  const [roleError, setRoleError] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [saving, setSaving] = React.useState(false);
  // Only the last request may fill the switches, however slow the others.
  const latest = React.useRef(0);

  const loadRole = async (next: string, userId = person?.user_id) => {
    const request = ++latest.current;
    setRole(next);
    setLoaded(null);
    setDraft({});
    setRoleError(null);
    setError(null);
    if (!next) return;
    try {
      const permissions = await client.template(next, userId);
      if (latest.current === request) setLoaded(permissions);
    } catch (failure) {
      if (latest.current === request) setRoleError(errorText(failure));
    }
  };

  const save = async () => {
    if (!person || !loaded) return;
    setSaving(true);
    setError(null);
    // A new role starts from its own defaults, so only then are those the base.
    const before = member?.job_role === role ? member.permissions : loaded;
    const shown = Object.fromEntries(
      loaded.map(({ code, allowed }) => [code, draft[code] ?? allowed])
    );
    const body = { job_role: role, permissions: changedPermissions(before, shown) };
    try {
      if (member) await client.update(member.assignment_id, body);
      else await client.add({ ...body, user_id: person.user_id });
      onSaved(member ? `${person.name}'s access is updated.` : `${person.name} is on the team.`);
    } catch (failure) {
      if (member && errorStatus(failure) === 404) onSaved(LEFT);
      else setError(errorText(failure));
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !saving && onClose()}>
      <DialogContent className="max-h-[90dvh] max-w-2xl overflow-y-auto max-sm:p-4">
        <DialogHeader>
          <DialogTitle>{member ? `Access for ${member.name}` : "Add to the team"}</DialogTitle>
          <DialogDescription>
            This access is for this job only. Changes apply as soon as you save.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-5">
          {member ? null : person ? (
            <div className="flex items-center justify-between gap-3 rounded-xl border border-border px-4 py-2.5 text-sm">
              <p className="min-w-0 break-words font-medium">{person.name}</p>
              <Button size="sm" variant="outline" disabled={saving} onClick={() => setPerson(null)}>
                Change
              </Button>
            </div>
          ) : (
            <ColleaguePicker
              client={client}
              onPick={(picked) => {
                setPerson(picked);
                const suggested = roles.find(({ key }) => key === picked.suggested_job_role)?.key;
                void loadRole(role || suggested || "", picked.user_id);
              }}
            />
          )}
          <FormField label="Role on this job" htmlFor="job-team-role" required>
            <select
              id="job-team-role"
              className={SELECT}
              disabled={saving}
              value={role}
              onChange={(event) => void loadRole(event.target.value)}
            >
              <option value="" disabled>
                Choose a role
              </option>
              {roles.map(({ key, label }) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </FormField>
          {roleError ? (
            <InlineError
              action={
                <Button size="sm" variant="outline" onClick={() => void loadRole(role)}>
                  Try again
                </Button>
              }
            >
              {roleError}
            </InlineError>
          ) : loaded ? (
            <section aria-label="Permissions" className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm">Set by the role. Change a switch for this person only.</p>
                <Button size="sm" variant="outline" disabled={saving} onClick={() => void loadRole(role)}>
                  Use the role&apos;s defaults
                </Button>
              </div>
              <PermissionSwitches
                disabled={saving}
                rows={loaded.map((item) => ({
                  code: item.code,
                  label: item.label,
                  group: item.group,
                  on: draft[item.code] ?? item.allowed,
                  locked:
                    item.locked_reason ??
                    (item.can_grant || item.allowed
                      ? null
                      : "You can only give a permission you hold on this job."),
                }))}
                onChange={(code, on) => setDraft((current) => ({ ...current, [code]: on }))}
              />
            </section>
          ) : role ? (
            <LoadingRows rows={4} label="Loading the role's permissions" />
          ) : null}
          {error ? <InlineError>{error}</InlineError> : null}
        </div>
        <DialogFooter className="gap-2">
          <Button variant="outline" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={saving || !person || !loaded} onClick={() => void save()}>
            {saving ? "Saving" : member ? "Save access" : "Add to the team"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function JobTeamCard({
  client,
  onChanged,
}: {
  /** Keep the same object between renders: a new one reads the team again. */
  client: JobTeamClient;
  /** The team changed, so the reader's own access may have. */
  onChanged?: () => void;
}) {
  const [team, setTeam] = React.useState<JobTeam | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [dialog, setDialog] = React.useState<{ member: JobTeamMember | null } | null>(null);
  const [removing, setRemoving] = React.useState(false);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      setTeam(await client.team());
      setLoadError(null);
    } catch (failure) {
      setLoadError(errorText(failure));
    }
  }, [client]);
  React.useEffect(() => {
    void load();
  }, [load]);

  const changed = async (message: string) => {
    setDialog(null);
    setError(null);
    setNotice(message);
    await load();
    onChanged?.();
  };

  const remove = async (member: JobTeamMember) => {
    setRemoving(true);
    setError(null);
    setNotice(null);
    try {
      await client.remove(member.assignment_id);
      await changed(`${member.name} is off the team and can no longer open this job.`);
    } catch (failure) {
      if (errorStatus(failure) === 404) await changed(LEFT);
      else setError(errorText(failure));
    } finally {
      setRemoving(false);
    }
  };

  return (
    <Card className="mb-6">
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-4 space-y-0">
        <div>
          <CardTitle>Team and permissions</CardTitle>
          <CardDescription>
            Who works on this job, and what each person may do on it.
          </CardDescription>
        </div>
        {team?.can_manage ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setNotice(null);
              setDialog({ member: null });
            }}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" /> Add team member
          </Button>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <p role="status" className={notice ? undefined : "sr-only"}>
          {notice}
        </p>
        {error ? <InlineError>{error}</InlineError> : null}
        {loadError ? (
          <ErrorState
            title="The team could not be loaded"
            description={loadError}
            action={
              <Button variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          />
        ) : !team ? (
          <LoadingRows rows={3} label="Loading the team" />
        ) : team.members.length === 0 ? (
          <EmptyState
            icon={Users}
            title="Nobody is on this job yet"
            description={
              team.can_manage
                ? "Add the people who will work on it."
                : "Somebody who manages this job's team can add people."
            }
          />
        ) : (
          <ul aria-label="Job team" className="divide-y divide-border rounded-xl border border-border">
            {team.members.map((member) => (
              <li key={member.assignment_id} className="space-y-3 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{member.name}</p>
                    <p className="break-all">
                      {[member.title, member.email].filter(Boolean).join(", ")}
                    </p>
                    <p className="mt-1 text-xs">
                      Added {new Date(member.assigned_at).toLocaleDateString()}
                      {member.assigned_by_name ? ` by ${member.assigned_by_name}` : ""}
                    </p>
                  </div>
                  <Badge variant="outline">{member.job_role_label}</Badge>
                </div>
                <Summary permissions={member.permissions} />
                {team.can_manage && member.can_edit ? (
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={removing}
                      aria-label={`Edit access for ${member.name}`}
                      onClick={() => {
                        setNotice(null);
                        setDialog({ member });
                      }}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Edit access
                    </Button>
                    <ConfirmButton
                      size="sm"
                      variant="outline"
                      disabled={removing}
                      aria-label={`Remove ${member.name} from this job`}
                      title={`Remove ${member.name} from this job?`}
                      description="They lose access to this job, its candidates and its reports at once. Their account and their other jobs stay, and so does the record of their time here."
                      confirmLabel="Remove"
                      onConfirm={() => void remove(member)}
                    >
                      <UserMinus className="h-3.5 w-3.5" aria-hidden="true" /> Remove
                    </ConfirmButton>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
      {dialog && team ? (
        <MemberDialog
          client={client}
          roles={team.job_roles}
          member={dialog.member}
          onClose={() => setDialog(null)}
          onSaved={(message) => void changed(message)}
        />
      ) : null}
    </Card>
  );
}
