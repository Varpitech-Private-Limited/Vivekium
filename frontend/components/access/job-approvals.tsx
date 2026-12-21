"use client";

/**
 * The approvals a job (or one application) needs under the company's rules:
 * where each stands, and asking for one. Draws nothing when none is needed.
 */
import * as React from "react";

import { InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { CAP } from "@/lib/permissions";
import {
  APPROVAL_STATUS,
  WORKFLOW_LABELS,
  errorText,
  type AccessPolicy,
  type Approval,
  type Approver,
  type JobApprovalsClient,
  type WorkflowType,
} from "@/lib/job-access";

type Needed = Exclude<WorkflowType, "offer">;

const WORKFLOWS: Record<
  Needed,
  /** `asks`: the permission that lets somebody ask for it. */
  { needed: keyof AccessPolicy; asks: string }
> = {
  requisition: { needed: "requisition_approval_required", asks: CAP.editJobDescription },
  framework: { needed: "framework_approval_required", asks: CAP.finalizeRoleDefinition },
  hiring_decision: { needed: "decision_approval_required", asks: CAP.decideProfile },
};

interface Loaded {
  policy: AccessPolicy;
  requests: Approval[];
}

function Steps({ steps }: { steps: Approval[] }) {
  if (steps.length === 0) return <p>Not asked for yet.</p>;
  return (
    <ol className="space-y-1">
      {steps.map((step) => (
        <li key={step.id} className="break-words">
          {step.approver_name ? `${step.approver_name}: ` : ""}
          <span className="font-medium">{APPROVAL_STATUS[step.status]}</span>
          {step.reason ? `. ${step.reason}` : ""}
        </li>
      ))}
    </ol>
  );
}

export function JobApprovalsCard({
  client,
  workflows,
  can,
}: {
  /** Keep the same object between renders: a new one reads everything again. */
  client: JobApprovalsClient;
  /** Keep the same list between renders. */
  workflows: readonly Needed[];
  /** What the reader may do on this job. */
  can: (capability: string) => boolean;
}) {
  const [data, setData] = React.useState<Loaded | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [asking, setAsking] = React.useState<Needed | null>(null);
  const [approvers, setApprovers] = React.useState<Approver[] | null>(null);
  /** In the order they were ticked, which is the order they are asked. */
  const [chosen, setChosen] = React.useState<string[]>([]);
  const [sending, setSending] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      const [policy, requests] = await Promise.all([client.policy(), client.requests()]);
      setData({ policy, requests });
    } catch (failure) {
      setLoadError(errorText(failure));
    }
  }, [client]);
  React.useEffect(() => {
    void load();
  }, [load]);

  if (loadError) {
    return (
      <InlineError
        className="mb-6"
        action={
          <Button size="sm" variant="outline" onClick={() => void load()}>
            Try again
          </Button>
        }
      >
        The approvals could not be loaded. {loadError}
      </InlineError>
    );
  }
  const shown = data
    ? workflows.filter(
        (workflow) =>
          data.policy[WORKFLOWS[workflow].needed] ||
          data.requests.some((item) => item.workflow_type === workflow)
      )
    : [];
  if (!data || shown.length === 0) return null;

  const ask = async (workflow: Needed) => {
    setAsking(workflow);
    setApprovers(null);
    setChosen([]);
    setError(null);
    try {
      setApprovers(await client.approvers(workflow));
    } catch (failure) {
      setAsking(null);
      setError(errorText(failure));
    }
  };

  const send = async (workflow: Needed) => {
    setSending(true);
    setError(null);
    try {
      await client.request(workflow, chosen);
      setAsking(null);
    } catch (failure) {
      setError(errorText(failure));
    }
    await load();
    setSending(false);
  };

  return (
    <Card className="mb-6">
      <CardHeader>
        <CardTitle>Approvals</CardTitle>
        <CardDescription>Your company asks for these before the work goes on.</CardDescription>
      </CardHeader>
      <CardContent className="divide-y divide-border text-sm">
        {shown.map((workflow) => {
          const { needed, asks } = WORKFLOWS[workflow];
          const label = WORKFLOW_LABELS[workflow];
          const steps = data.requests
            .filter((item) => item.workflow_type === workflow)
            .sort((a, b) => a.requested_at.localeCompare(b.requested_at) || a.sequence - b.sequence);
          const open = steps.some((step) => step.status === "pending");
          // A returned request is asked again, and only the later round counts.
          const returned = steps.filter((step) => step.status === "returned").at(-1)?.requested_at ?? "";
          const settled = steps.some(
            (step) => step.status === "approved" && step.requested_at > returned
          );
          return (
            <section key={workflow} aria-label={label} className="space-y-3 py-4 first:pt-0 last:pb-0">
              <h4 className="font-semibold">{label}</h4>
              <Steps steps={steps} />
              {!can(asks) || open || settled || !data.policy[needed] ? null : asking !== workflow ? (
                <Button size="sm" variant="outline" onClick={() => void ask(workflow)}>
                  Ask for approval
                </Button>
              ) : !approvers ? (
                <LoadingRows rows={1} label="Loading approvers" />
              ) : approvers.length === 0 ? (
                <p>
                  Nobody else may approve this yet. Give a colleague that permission under Team and
                  permissions.
                </p>
              ) : (
                <fieldset className="space-y-3" disabled={sending}>
                  <legend className="font-medium">
                    Who should approve? They are asked in the order you tick them.
                  </legend>
                  {approvers.map((person) => {
                    const place = chosen.indexOf(person.user_id);
                    const id = `${workflow}-${person.user_id}`;
                    return (
                      <div key={person.user_id} className="flex items-start gap-3">
                        <Checkbox
                          id={id}
                          className="mt-0.5"
                          checked={place >= 0}
                          onCheckedChange={(on) =>
                            setChosen((now) =>
                              on === true
                                ? [...now, person.user_id]
                                : now.filter((other) => other !== person.user_id)
                            )
                          }
                        />
                        <label htmlFor={id} className="min-w-0 break-words">
                          {person.name}, {person.title}
                          {place >= 0 && chosen.length > 1 ? ` (step ${place + 1})` : ""}
                        </label>
                      </div>
                    );
                  })}
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      disabled={sending || chosen.length === 0}
                      onClick={() => void send(workflow)}
                    >
                      {sending ? "Sending" : "Send request"}
                    </Button>
                    <Button size="sm" variant="outline" disabled={sending} onClick={() => setAsking(null)}>
                      Cancel
                    </Button>
                  </div>
                </fieldset>
              )}
            </section>
          );
        })}
        {error ? <InlineError className="mt-4">{error}</InlineError> : null}
      </CardContent>
    </Card>
  );
}
