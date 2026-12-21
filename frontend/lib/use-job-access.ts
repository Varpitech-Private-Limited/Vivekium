"use client";

/**
 * What this person may do on ONE job, from `GET /jobs/{id}/access`.
 *
 * The capability list says what an account may do somewhere; only this says
 * what it may do here, so a job surface asks this `can` and not the account's.
 * It answers no until the server has answered. The server decides every
 * request again; this only keeps a control from being offered in vain.
 */
import * as React from "react";

import { apiGet } from "@/lib/api";
import { errorStatus, errorText, type JobAccess } from "@/lib/job-access";
import type { Capability } from "@/lib/types";
import { usePermissions } from "@/lib/use-permissions";

interface Answer {
  jobId: string;
  access: JobAccess | null;
  error: string | null;
  /** The job does not exist for this person. */
  missing: boolean;
}

export interface JobAccessState extends Omit<Answer, "jobId"> {
  can: (capability: Capability) => boolean;
  /** True until the first answer for this job. */
  loading: boolean;
  /** Ask again, after a change to the job's team. */
  reload: () => void;
}

export function useJobAccess(jobId: string): JobAccessState {
  // A new list after a refusal or a role change means this answer is old too.
  const { capabilities } = usePermissions();
  const [answer, setAnswer] = React.useState<Answer | null>(null);
  const [attempt, setAttempt] = React.useState(0);
  // A refusal here refreshes the capability list, which would ask again forever.
  const refused = React.useRef("");

  React.useEffect(() => {
    if (!jobId || refused.current === jobId) return;
    let active = true;
    apiGet<JobAccess>(`/jobs/${jobId}/access`)
      .then((access) => {
        if (active) setAnswer({ jobId, access, error: null, missing: false });
      })
      .catch((error: unknown) => {
        if (!active) return;
        if ([403, 404].includes(errorStatus(error) ?? 0)) {
          refused.current = jobId;
          setAnswer({ jobId, access: null, error: null, missing: true });
          return;
        }
        // A dropped connection is not a refusal: keep the last answer.
        setAnswer((last) => ({
          jobId,
          access: last?.jobId === jobId ? last.access : null,
          error: errorText(error),
          missing: false,
        }));
      });
    return () => {
      active = false;
    };
  }, [jobId, capabilities, attempt]);

  const current = answer?.jobId === jobId ? answer : null;
  const access = current?.access ?? null;
  const can = React.useCallback(
    (capability: Capability) => access?.permissions.includes(capability) ?? false,
    [access]
  );
  const reload = React.useCallback(() => {
    refused.current = "";
    setAttempt((count) => count + 1);
  }, []);
  return {
    can,
    access,
    error: current?.error ?? null,
    missing: current?.missing ?? false,
    loading: !current,
    reload,
  };
}
