"use client";

/**
 * The company's rules above every job: what a role may never do here, and
 * which approvals are needed (owner specification 2026-12-21, sections 5 and 8).
 */
import * as React from "react";

import { ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FormField } from "@/components/ui/form";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  errorText,
  type AccessPolicy,
  type CompanyAccessClient,
  type RoleLimits,
} from "@/lib/job-access";
import { PermissionSwitches } from "./permission-switches";

const SELECT =
  "block h-10 w-full max-w-sm rounded-lg border border-input bg-surface px-3 text-sm";

/** One read with its failure and a way to repeat it. */
function useLoaded<T>(read: () => Promise<T>) {
  const [value, setValue] = React.useState<T | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const load = React.useCallback(async () => {
    setError(null);
    try {
      setValue(await read());
    } catch (failure) {
      setError(errorText(failure));
    }
  }, [read]);
  React.useEffect(() => {
    void load();
  }, [load]);
  return { value, setValue, error, load };
}

export function RoleLimitsCard({ client }: { client: CompanyAccessClient }) {
  const { value: roles, error: loadError, load } = useLoaded(client.limits);
  const [role, setRole] = React.useState("");
  const [draft, setDraft] = React.useState<Record<string, boolean>>({});
  const [saving, setSaving] = React.useState(false);
  const [message, setMessage] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const current: RoleLimits | undefined = roles?.find((item) => item.role === role) ?? roles?.[0];

  const allowed = (item: RoleLimits["capabilities"][number]) =>
    item.allowed_by_product && (draft[item.code] ?? !item.denied);
  const changed = current?.capabilities.some(
    (item) => item.allowed_by_product && allowed(item) === item.denied
  );

  const save = async () => {
    if (!current) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      await client.saveLimits(
        current.role,
        current.capabilities
          .filter((item) => item.allowed_by_product && !allowed(item))
          .map((item) => item.code)
      );
      await load();
      setDraft({});
      setMessage(`Limits for ${current.label} are saved and apply now.`);
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Role limits</CardTitle>
        <CardDescription>
          What each role may be given in your company. A permission switched off here is off for
          everybody in that role, on every job, whatever else was set for them.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {loadError ? (
          <ErrorState
            title="The role limits could not be loaded"
            description={loadError}
            action={
              <Button variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          />
        ) : !roles ? (
          <LoadingRows rows={4} label="Loading role limits" />
        ) : current ? (
          <>
            <FormField label="Role" htmlFor="role-limits-role">
              <select
                id="role-limits-role"
                className={SELECT}
                disabled={saving}
                value={current.role}
                onChange={(event) => {
                  setRole(event.target.value);
                  setDraft({});
                  setMessage(null);
                  setError(null);
                }}
              >
                {roles.map((item) => (
                  <option key={item.role} value={item.role}>
                    {item.label}
                  </option>
                ))}
              </select>
            </FormField>
            <ReadOnlyNotice
              canEdit={current.can_edit}
              resource="this role's limits"
              message="These limits are set by somebody above this role."
            />
            <PermissionSwitches
              disabled={saving || !current.can_edit}
              rows={current.capabilities.map((item) => ({
                code: item.code,
                label: item.label,
                group: item.group,
                on: allowed(item),
                locked: item.allowed_by_product
                  ? null
                  : `Vivekium never gives this to the ${current.label} role.`,
              }))}
              onChange={(code, on) => {
                setMessage(null);
                setDraft((now) => ({ ...now, [code]: on }));
              }}
            />
            {error ? <InlineError>{error}</InlineError> : null}
            <div className="flex flex-wrap items-center gap-3">
              <Button disabled={saving || !changed} onClick={() => void save()}>
                {saving ? "Saving" : "Save limits"}
              </Button>
              <p role="status" className="text-sm">
                {message}
              </p>
            </div>
          </>
        ) : null}
      </CardContent>
    </Card>
  );
}

const POLICY: { key: keyof AccessPolicy; label: string; about: string }[] = [
  {
    key: "requisition_approval_required",
    label: "A job needs approval before it is published",
    about: "Somebody who may approve requisitions agrees to the opening first.",
  },
  {
    key: "framework_approval_required",
    label: "The skills and outcomes need approval",
    about: "What candidates are compared with is agreed before it is used.",
  },
  {
    key: "decision_approval_required",
    label: "The final hiring decision needs approval",
    about: "Nobody is selected until an approver agrees.",
  },
  {
    key: "requester_may_approve",
    label: "People may approve what they asked for",
    about: "Leave this off to have a second person look at every request.",
  },
];

export function ApprovalPolicyCard({ client }: { client: CompanyAccessClient }) {
  const { value: policy, setValue, error: loadError, load } = useLoaded(client.policy);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const change = async (key: keyof AccessPolicy, on: boolean) => {
    if (!policy) return;
    setSaving(true);
    setError(null);
    try {
      setValue(await client.savePolicy({ ...policy, [key]: on }));
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Approvals</CardTitle>
        <CardDescription>
          Which steps wait for somebody to agree. Each switch is saved when you change it.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {loadError ? (
          <ErrorState
            title="The approval rules could not be loaded"
            description={loadError}
            action={
              <Button variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          />
        ) : !policy ? (
          <LoadingRows rows={4} label="Loading approval rules" />
        ) : (
          <ul className="divide-y divide-border">
            {POLICY.map(({ key, label, about }) => (
              <li key={key} className="flex items-start justify-between gap-4 py-3">
                <div className="min-w-0">
                  <Label htmlFor={`policy-${key}`}>{label}</Label>
                  <p id={`policy-${key}-about`} className="mt-1 text-sm">
                    {about}
                  </p>
                </div>
                <Switch
                  id={`policy-${key}`}
                  aria-describedby={`policy-${key}-about`}
                  checked={policy[key]}
                  disabled={saving}
                  onCheckedChange={(on) => void change(key, on)}
                />
              </li>
            ))}
          </ul>
        )}
        {error ? <InlineError>{error}</InlineError> : null}
      </CardContent>
    </Card>
  );
}
