"use client";

// The interview waits until every project the candidate gave is read or
// removed (services/projects/gate.py). A project that could not be read is
// settled here, with its reason, so the wait never becomes a dead end. The
// page asks for the readiness again by itself, and each answer reads the
// projects again.

import * as React from "react";
import Link from "next/link";

import { ConfirmButton } from "@/components/confirm-button";
import { InlineError } from "@/components/page-primitives";
import { StatusBadge, type Project } from "@/components/projects-section";
import { Button } from "@/components/ui/button";
import { apiDelete, apiGet, apiPost } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";

export const READING_FIRST = "Your questions draw on the projects you added, so we read them first.";

/** `readiness` is the last readiness answer: the projects are read while it
 *  is `waiting_projects`, and read again each time a new answer arrives. */
export function useProjects(readiness: { state: string }) {
  const [projects, setProjects] = React.useState<Project[]>([]);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  // The server's own sentence is out of date from an action to the next answer.
  const [acted, setActed] = React.useState(false);

  const read = React.useCallback(async () => {
    setProjects((await apiGet<{ projects: Project[] }>("/portal/me/projects")).projects);
  }, []);

  React.useEffect(() => {
    setActed(false);
    if (readiness.state !== "waiting_projects") return;
    read().then(
      () => setNotice(null),
      (error) => setNotice(`Your projects could not be loaded. ${apiErrorMessage(error)}`)
    );
  }, [readiness, read]);

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setNotice(null);
    try {
      await work();
      setActed(true);
      await read();
    } catch (error) {
      setNotice(apiErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };
  const failed = projects.filter((project) => project.status.startsWith("failed"));
  return { failed, notice, busy, acted, act };
}

export function FailedProjects({ failed, notice, busy, act }: ReturnType<typeof useProjects>) {
  return (
    <div className="mt-6 w-full text-left">
      {failed.length > 0 ? (
        <ul className="divide-y divide-border border-y border-border">
          {failed.map((project) => (
            <li key={project.id} className="py-4 text-sm">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h2 className="min-w-0 font-medium [overflow-wrap:anywhere]">{project.name}</h2>
                <StatusBadge status={project.status} />
              </div>
              <p className="mt-1">{project.status_detail}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {project.can_retry ? (
                  <Button size="sm" disabled={busy} aria-label={`Retry ${project.name}`} onClick={() => void act(() => apiPost(`/portal/me/projects/${project.id}/reprocess`))}>
                    Retry
                  </Button>
                ) : null}
                <ConfirmButton
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  aria-label={`Remove ${project.name}`}
                  title={`Remove ${project.name}?`}
                  description="Your assessment goes ahead without this project. To use it later, you would have to add it again."
                  confirmLabel="Remove"
                  onConfirm={() => void act(() => apiDelete(`/portal/me/projects/${project.id}`))}
                >
                  Remove
                </ConfirmButton>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
      <InlineError className="mt-4">{notice}</InlineError>
      {failed.length > 0 || notice ? (
        <Button className="mt-4" size="sm" variant="outline" asChild>
          <Link href="/portal/profile#projects">Open My Profile</Link>
        </Button>
      ) : null}
    </div>
  );
}
