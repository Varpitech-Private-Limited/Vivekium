"use client";

// The job's V-HINT settings (review, then a one-way lock) and the candidate
// list in words. The server decides who may edit; `can_edit` only hides.
import * as React from "react";
import Link from "next/link";

import { VivekiumAiMark } from "@/components/brand";
import { InlineError, LoadingFields } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { RatingLabel } from "@/components/rating-label";
import { api } from "@/lib/api";
import { uploadDirect } from "@/lib/direct-upload";
import { CAP } from "@/lib/permissions";
import { useJobAccess } from "@/lib/use-job-access";
import { JoinStayFields, joinStayBody, joinStayForm } from "./join-stay-fields";
import type { VHintListRow, VHintSettings } from "./types";

const JOB_GRADES = ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"];
const WORK_MODES = ["Work from office", "Work from home", "Hybrid"];
const PARAMETERS = [
  ["A", "Job-based requirements"],
  ["B", "Functional alignment"],
  ["C", "Business match"],
  ["D", "Performance outcomes"],
] as const;
const SELECT = "mt-1 block h-10 w-full rounded-md border border-input bg-background px-3 text-sm";

const form = (settings: VHintSettings) => ({
  job_grade: settings.job_grade ?? "",
  outcomes: Array.from({ length: 5 }, (_, index) => settings.outcomes[index]?.text ?? ""),
  pay_min_inr: settings.pay_min_inr?.toString() ?? "",
  pay_max_inr: settings.pay_max_inr?.toString() ?? "",
  joining_window_days: settings.joining_window_days?.toString() ?? "",
  work_mode: settings.work_mode ?? "",
  work_location: settings.work_location ?? "",
  join: joinStayForm(settings.join_stay),
  reason: "",
});
type Draft = ReturnType<typeof form>;

function SettingsCard({ jobId }: { jobId: string }) {
  const url = `/api/v2/vhint/jobs/${jobId}/settings`;
  const [settings, setSettings] = React.useState<VHintSettings | null>(null);
  const [draft, setDraft] = React.useState<Draft | null>(null);
  const [message, setMessage] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const load = React.useCallback(async () => {
    const next = await api<VHintSettings>(url);
    setSettings(next);
    setDraft(form(next));
  }, [url]);
  const start = React.useCallback(() => {
    setMessage(null);
    load().catch((cause: Error) => setMessage(cause.message));
  }, [load]);
  React.useEffect(start, [start]);

  if (!settings || !draft) {
    return message ? (
      <InlineError action={<Button size="sm" variant="outline" onClick={start}>Try again</Button>}>
        {message}
      </InlineError>
    ) : (
      <LoadingFields fields={5} label="Loading settings" />
    );
  }
  const locked = settings.lock_status === "Locked";
  const set = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch });
  const amount = (value: string) => (value.trim() === "" ? null : Number(value));

  const run = async (work: () => Promise<string>) => {
    setBusy(true);
    setMessage(null);
    try {
      setMessage(await work());
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "That did not work.");
    } finally {
      setBusy(false);
    }
  };

  const save = () =>
    api<VHintSettings>(url, {
      method: "PUT",
      body: {
        job_grade: draft.job_grade || null,
        // The source stays "ai" only while the suggested words are unchanged.
        outcomes: draft.outcomes
          .map((text, index) => ({
            text: text.trim(),
            source:
              settings.outcomes[index]?.text === text.trim()
                ? settings.outcomes[index].source
                : "edited",
          }))
          .filter((outcome) => outcome.text),
        // Sent only by someone who was shown the pay range.
        ...(settings.can_edit
          ? { pay_min_inr: amount(draft.pay_min_inr), pay_max_inr: amount(draft.pay_max_inr) }
          : {}),
        joining_window_days: amount(draft.joining_window_days),
        work_mode: draft.work_mode || null,
        work_location: draft.work_location || null,
        // Sent only when changed, so a save elsewhere never versions these.
        ...(JSON.stringify(draft.join) !== JSON.stringify(joinStayForm(settings.join_stay))
          ? { join_stay: joinStayBody(draft.join) }
          : {}),
        reason: draft.reason || null,
      },
    });

  const field = (label: string, key: keyof Draft, type = "text") => (
    <label className="block text-sm font-medium">
      {label}
      <Input
        type={type}
        disabled={!settings.can_edit}
        value={draft[key] as string}
        onChange={(event) => set({ [key]: event.target.value })}
      />
    </label>
  );
  const choose = (label: string, key: "job_grade" | "work_mode", options: string[]) => (
    <label className="block text-sm font-medium">
      {label}
      <select
        className={SELECT}
        disabled={!settings.can_edit}
        value={draft[key]}
        onChange={(event) => set({ [key]: event.target.value })}
      >
        <option value="">Not set</option>
        {options.map((option) => (
          <option key={option}>{option}</option>
        ))}
      </select>
    </label>
  );

  return (
    <Card>
      <CardHeader>
        <h2 className="text-lg font-bold">Job settings: {settings.lock_status}</h2>
      </CardHeader>
      <CardContent className="space-y-4">
        {choose("Job level", "job_grade", JOB_GRADES)}
        {settings.emphasis ? (
          <p className="text-sm">
            Emphasis.{" "}
            {PARAMETERS.map(([key, label]) => `${label}: ${settings.emphasis?.[key]}`).join(", ")}
          </p>
        ) : null}
        <fieldset className="space-y-2">
          <legend className="text-sm font-semibold">Five performance outcomes</legend>
          {draft.outcomes.map((text, index) => (
            <Textarea
              key={index}
              aria-label={`Performance outcome ${["one", "two", "three", "four", "five"][index]}`}
              disabled={!settings.can_edit}
              value={text}
              onChange={(event) =>
                set({
                  outcomes: draft.outcomes.map((old, at) => (at === index ? event.target.value : old)),
                })
              }
            />
          ))}
          {settings.kpi_file_attached ? (
            <p className="text-sm">
              A KPI or KRA file is attached. It is deleted when the settings are locked.
            </p>
          ) : null}
          {settings.can_edit && !locked ? (
            <label className="block text-sm font-medium">
              Attach the job&apos;s KPIs or KRAs (PDF or DOCX) to have them condensed into five
              <Input
                type="file"
                accept=".pdf,.docx"
                disabled={busy || !draft.job_grade}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  event.target.value = "";
                  if (!file) return;
                  void run(async () => {
                    await save();
                    const uploadId = await uploadDirect("kpi-file", file);
                    await api(`${url}/kpi-file`, { method: "POST", body: { upload_id: uploadId } });
                    await load();
                    return "The file is being condensed into five outcomes. Choose Show latest in a moment.";
                  });
                }}
              />
            </label>
          ) : null}
        </fieldset>
        <div className="grid gap-3 sm:grid-cols-2">
          {settings.can_edit ? field("Lowest yearly pay (rupees)", "pay_min_inr", "number") : null}
          {settings.can_edit ? field("Highest yearly pay (rupees)", "pay_max_inr", "number") : null}
          {field("Joining window (days)", "joining_window_days", "number")}
          {choose("Work mode", "work_mode", WORK_MODES)}
          {field("Work location", "work_location")}
        </div>
        <JoinStayFields
          draft={draft.join}
          onChange={(join) => set({ join })}
          canEdit={settings.can_edit}
          busy={busy}
          onSuggest={
            locked
              ? undefined
              : () =>
                  run(async () => {
                    await save();
                    await api(`${url}/suggest-join-stay`, { method: "POST" });
                    return "Suggestions are being written. Choose Show latest in a moment.";
                  })
          }
        />
        {locked && settings.can_edit
          ? field("Reason for a change after the lock", "reason")
          : null}
        {settings.can_edit ? (
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={busy}
              onClick={() => run(async () => (await save(), await load(), "Saved."))}
            >
              Save
            </Button>
            {!locked ? (
              <>
                <Button
                  variant="outline"
                  disabled={busy || !draft.job_grade}
                  onClick={() =>
                    run(async () => {
                      await save();
                      await api(`${url}/suggest-outcomes`, { method: "POST" });
                      return "Suggestions are being written. Choose Show latest in a moment.";
                    })
                  }
                >
                  Suggest outcomes
                </Button>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => run(async () => (await load(), "Showing the latest."))}
                >
                  Show latest
                </Button>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => {
                    if (!window.confirm("Lock the job level, outcomes and Join and Stay answers? The lock cannot be removed.")) return;
                    void run(async () => {
                      await save();
                      await api(`${url}/lock`, { method: "POST" });
                      await load();
                      return "Locked.";
                    });
                  }}
                >
                  Confirm and lock
                </Button>
              </>
            ) : null}
          </div>
        ) : null}
        {message ? (
          <p role="status" className="text-sm font-medium">
            {message}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}

function CandidateList({ jobId, rows }: { jobId: string; rows: VHintListRow[] }) {
  if (rows.length === 0) {
    return (
      <p className="text-sm">
        No V-HINT Analysis yet. One is written after an assessment on a locked job.
      </p>
    );
  }
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.link_id} className="space-y-1 rounded-md border p-3">
          <p className="flex flex-wrap items-center gap-2">
            <Link className="font-semibold underline" href={`/org/jobs/${jobId}/vhint/${row.link_id}`}>
              {row.candidate_name ?? "Candidate"}
            </Link>
            {row.phrase ? <RatingLabel label={row.phrase} /> : null}
          </p>
          {row.grades ? (
            <p className="text-sm">
              {PARAMETERS.map(([key, label]) => `${label}: ${row.grades?.[key]}`).join(", ")}
            </p>
          ) : row.status === "Processing" ? (
            // The report page shows the writing as it happens.
            <p className="flex items-start gap-2 text-sm">
              <VivekiumAiMark size={16} thinking />
              <span role="status">{row.detail}</span>
            </p>
          ) : (
            <p className="text-sm">{row.detail}</p>
          )}
          {row.decision ? (
            <p className="text-sm text-muted-foreground">Decision: {row.decision}</p>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

export function VHintJobPanel({ jobId }: { jobId: string }) {
  const [rows, setRows] = React.useState<VHintListRow[] | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  // The settings alone bring people here who may not read the reports.
  const access = useJobAccess(jobId);
  const canRead = access.can(CAP.viewCandidateReports);

  React.useEffect(() => {
    if (!canRead) return;
    api<VHintListRow[]>(`/api/v2/vhint/jobs/${jobId}/analyses`)
      .then(setRows)
      .catch((cause: Error) => setError(cause.message));
  }, [jobId, canRead]);

  return (
    <div className="space-y-6">
      <SettingsCard jobId={jobId} />
      {access.error ? <InlineError>{access.error}</InlineError> : null}
      {canRead ? (
        <section aria-labelledby="vhint-candidates" className="space-y-3">
          <h2 id="vhint-candidates" className="text-lg font-bold">
            Candidates
          </h2>
          {error ? <p className="text-sm">{error}</p> : null}
          {rows ? <CandidateList jobId={jobId} rows={rows} /> : null}
        </section>
      ) : null}
    </div>
  );
}
