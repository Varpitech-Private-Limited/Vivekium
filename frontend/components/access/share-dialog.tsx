"use client";

/**
 * Share one candidate with a colleague on the job. The server sends them a link
 * and refuses anybody who may not already see it, so nobody gains access here.
 */
import * as React from "react";

import { InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { useToast } from "@/components/ui/toast";
import { apiPost } from "@/lib/api";
import { errorText, type JobTeamMember } from "@/lib/job-access";
import { jobTeamClient } from "@/lib/job-access-client";
import { CAP } from "@/lib/permissions";

type Item = "profile" | "report";
const ITEMS: Record<Item, { label: string; needs: string }> = {
  profile: { label: "Candidate profile", needs: CAP.viewReviewScreen },
  report: { label: "V-HINT Analysis", needs: CAP.viewCandidateReports },
};
const SELECT = "block h-10 w-full rounded-lg border border-input bg-surface px-3 text-sm";

export function ShareDialog({
  jobId,
  linkId,
  candidateName,
  items,
  onClose,
}: {
  jobId: string;
  linkId: string;
  candidateName: string;
  /** What the reader may share on this job. */
  items: Item[];
  onClose: () => void;
}) {
  const { toast } = useToast();
  const [team, setTeam] = React.useState<JobTeamMember[] | null>(null);
  const [item, setItem] = React.useState<Item>(items[0]);
  const [colleague, setColleague] = React.useState("");
  const [sending, setSending] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    jobTeamClient(jobId)
      .team()
      .then(
        ({ members }) => active && setTeam(members),
        (failure: unknown) => active && setError(errorText(failure))
      );
    return () => {
      active = false;
    };
  }, [jobId]);

  // shortcut: offers the job's team only, add company-wide colleagues when the server lists them.
  const people = (team ?? []).filter((member) =>
    member.permissions.some(({ code, allowed }) => allowed && code === ITEMS[item].needs)
  );

  const send = async () => {
    setSending(true);
    setError(null);
    try {
      await apiPost(`/applications/${linkId}/share`, { item, user_id: colleague });
      toast({ title: "Shared", description: "Your colleague gets an email with a link." });
      onClose();
    } catch (failure) {
      setError(errorText(failure));
      setSending(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !sending && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Share {candidateName}</DialogTitle>
          <DialogDescription>
            Only a colleague who may already see this candidate on this job can receive it.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <FormField label="What to share" htmlFor="share-item">
            <select
              id="share-item"
              className={SELECT}
              disabled={sending}
              value={item}
              onChange={(event) => {
                setItem(event.target.value as Item);
                setColleague("");
              }}
            >
              {items.map((key) => (
                <option key={key} value={key}>
                  {ITEMS[key].label}
                </option>
              ))}
            </select>
          </FormField>
          {!team ? (
            error ? null : <LoadingRows rows={1} label="Loading colleagues" />
          ) : people.length === 0 ? (
            <p className="text-sm">Nobody on this job&apos;s team may see this yet.</p>
          ) : (
            <FormField label="Colleague" htmlFor="share-colleague" required>
              <select
                id="share-colleague"
                className={SELECT}
                disabled={sending}
                value={colleague}
                onChange={(event) => setColleague(event.target.value)}
              >
                <option value="" disabled>
                  Choose a colleague
                </option>
                {people.map((member) => (
                  <option key={member.user_id} value={member.user_id}>
                    {member.name}, {member.job_role_label}
                  </option>
                ))}
              </select>
            </FormField>
          )}
          {error ? <InlineError>{error}</InlineError> : null}
        </div>
        <DialogFooter className="gap-2">
          <Button variant="outline" disabled={sending} onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={sending || !colleague} onClick={() => void send()}>
            {sending ? "Sharing" : "Share"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
