"use client";

// The job's V-HINT settings (review, then a one-way lock) and the candidate
// list in words. The server decides who may edit; `can_edit` only hides.
import * as React from "react";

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
import { reportTabUrl } from "@/lib/vhint-report";
import { AgreedResultsFields, RESULT_COUNT, resultDrafts, resultsBody } from "./agreed-results";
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
  outcomes: resultDrafts(settings.outcomes),
  pasted: "",
  ai_skills_importance: settings.ai_skills_importance ?? "",
  settled: "",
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
  const definition = settings.level_definitions?.find((entry) => entry.level === draft.job_grade)?.definition;
  const lowerThanSuggested =
    Boolean(settings.suggested_level && draft.job_grade) &&
    JOB_GRADES.indexOf(draft.job_grade) < JOB_GRADES.indexOf(settings.suggested_level ?? "");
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
        // The source stays "ai" or "kpi" only while the suggested words are unchanged.
        outcomes: resultsBody(draft.outcomes, settings.outcomes),
        ai_skills_importance: draft.ai_skills_importance || null,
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
        {definition ? <p className="text-sm text-muted-foreground">{definition}</p> : null}
        {settings.suggested_level ? (
          <p className="text-sm">
            Suggested from the duties and reporting line: {settings.suggested_level}. You can choose
            another level.
            {lowerThanSuggested ? ` The V-HINT Analysis will say "Assessed at ${draft.job_grade} level".` : ""}
          </p>
        ) : null}
        {settings.emphasis ? (
          <p className="text-sm">
            Emphasis.{" "}
            {PARAMETERS.map(([key, label]) => `${label}: ${settings.emphasis?.[key]}`).join(", ")}
          </p>
        ) : null}
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold">Five agreed results</legend>
          <p className="text-sm">
            The results this job is measured by after joining. Upload or paste the company&apos;s
            KRAs, KPIs, OKRs or a blank appraisal sheet, or ask our agents to recommend them. The
            company sets every target. Candidates never see these.
          </p>
          <AgreedResultsFields
            drafts={draft.outcomes}
            onChange={(outcomes) => set({ outcomes })}
            canEdit={settings.can_edit}
            resultTypes={settings.result_types}
            importance={settings.importance_choices}
          />
          <p role="status" className="text-sm font-medium">
            {settings.results_confirmed
              ? "The five agreed results are confirmed."
              : `Not confirmed yet. Publishing stays inactive until the company confirms all ${RESULT_COUNT}.`}
          </p>
          {settings.suggested_capabilities?.length ? (
            <p className="text-sm">
              Behaviours the sheet named, for the capabilities in the skills:{" "}
              {settings.suggested_capabilities.join(", ")}.
            </p>
          ) : null}
          {settings.kpi_file_attached ? (
            <p className="text-sm">
              A KPI or KRA file is attached. It is deleted when the job is published or the settings
              are locked.
            </p>
          ) : null}
          {settings.can_edit && !locked ? (
            <>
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
                      return "The file is being condensed into five agreed results. Choose Show latest in a moment.";
                    });
                  }}
                />
              </label>
              <label className="block text-sm font-medium">
                Or paste KRAs, KPIs, OKRs or a blank appraisal sheet. Names, ratings and comments are
                removed and never used.
                <Textarea
                  rows={4}
                  disabled={busy}
                  value={draft.pasted}
                  onChange={(event) => set({ pasted: event.target.value })}
                />
              </label>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  disabled={busy || !draft.job_grade}
                  onClick={() =>
                    run(async () => {
                      await save();
                      if (draft.pasted.trim()) {
                        await api(url, { method: "PUT", body: { pasted_results: draft.pasted } });
                      }
                      await api(`${url}/suggest-outcomes`, { method: "POST" });
                      set({ pasted: "" });
                      return "Our agents are recommending five agreed results. Choose Show latest in a moment.";
                    })
                  }
                >
                  Recommend agreed results
                </Button>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await api(url, {
                        method: "PUT",
                        body: {
                          outcomes: resultsBody(draft.outcomes, settings.outcomes),
                          results_confirmed: true,
                        },
                      });
                      await load();
                      return "The five agreed results are confirmed.";
                    })
                  }
                >
                  Confirm the five agreed results
                </Button>
              </div>
            </>
          ) : null}
        </fieldset>
        <label className="block text-sm font-medium">
          Importance of AI skills for this job
          <select
            className={SELECT}
            disabled={!settings.can_edit}
            value={draft.ai_skills_importance}
            onChange={(event) => set({ ai_skills_importance: event.target.value })}
          >
            <option value="">Not set</option>
            {(settings.ai_skills_choices ?? ["Essential", "Useful", "Not needed"]).map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
        </label>
        <LeadersAgreement
          settings={settings}
          busy={busy}
          locked={locked}
          settled={draft.settled}
          onSettledChange={(settled) => set({ settled })}
          act={(body, done) =>
            run(async () => {
              await api(url, { method: "PUT", body });
              await load();
              return done;
            })
          }
        />
        <GradeMeanings
          settings={settings}
          busy={busy}
          locked={locked}
          onAgree={() =>
            run(async () => {
              await api(url, { method: "PUT", body: { grades_agreed: true } });
              await load();
              return "The meaning of the grades is agreed.";
            })
          }
        />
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
                  disabled={busy}
                  onClick={() => run(async () => (await load(), "Showing the latest."))}
                >
                  Show latest
                </Button>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => {
                    if (!window.confirm("Lock the job level, the five agreed results and the Join and Stay answers? The lock cannot be removed.")) return;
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

/** Section 7: the meaning of each grade, agreed before the lock. */
function GradeMeanings({
  settings, busy, locked, onAgree,
}: { settings: VHintSettings; busy: boolean; locked: boolean; onAgree: () => void }) {
  const meanings = settings.grade_meanings ?? [];
  return (
    <section aria-labelledby="grade-meanings" className="space-y-2">
      <h3 id="grade-meanings" className="text-sm font-semibold">
        Agree the meaning of the grades before publishing
      </h3>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left">
            <th className="py-1 pr-3 font-semibold">Grade</th>
            <th className="py-1 font-semibold">Meaning</th>
          </tr>
        </thead>
        <tbody>
          {meanings.map((row) => (
            <tr key={row.grade} className="border-t">
              <td className="py-1 pr-3 align-top font-medium">{row.grade}</td>
              <td className="py-1">{row.meaning}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {settings.grades_agreed ? (
        <p className="text-sm font-medium">The hiring team agreed these meanings.</p>
      ) : settings.can_edit && !locked ? (
        <Button variant="outline" disabled={busy} onClick={onAgree}>
          We agree the meaning of the grades
        </Button>
      ) : (
        <p className="text-sm">Not agreed yet. The lock waits for it.</p>
      )}
    </section>
  );
}

/** Section 3: if leaders disagree, both statements are shown and they settle it. */
function LeadersAgreement({
  settings, busy, locked, settled, onSettledChange, act,
}: {
  settings: VHintSettings;
  busy: boolean;
  locked: boolean;
  settled: string;
  onSettledChange: (value: string) => void;
  act: (body: Record<string, unknown>, done: string) => void;
}) {
  const leaders = settings.leaders ?? [];
  const disagreement = settings.leaders_disagreement;
  const statements = disagreement?.statements?.length ? disagreement.statements : leaders;
  if (!disagreement && !leaders.length) return null;
  return (
    <section aria-labelledby="leaders-inputs" className="space-y-2">
      <h3 id="leaders-inputs" className="text-sm font-semibold">
        Leaders&apos; inputs for this job
      </h3>
      {statements.length ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {statements.map((side) => (
            <div key={side.label} className="rounded-md border p-3 text-sm">
              <p className="font-semibold">{side.label}</p>
              <ul className="mt-1 list-disc space-y-1 pl-5">
                {side.lines.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      ) : null}
      {disagreement && !disagreement.settled && !disagreement.is_settled ? (
        <div className="space-y-2">
          <p role="status" className="text-sm font-medium">
            The leaders&apos; statements disagree. Ask them to settle it before the lock.
          </p>
          {settings.can_read_leaders && !locked ? (
            <>
              <label className="block text-sm font-medium">
                What the leaders agreed
                <Textarea
                  rows={2}
                  disabled={busy}
                  value={settled}
                  onChange={(event) => onSettledChange(event.target.value)}
                />
              </label>
              <Button
                variant="outline"
                disabled={busy || !settled.trim()}
                onClick={() => act({ leaders_settled: settled }, "Recorded what the leaders agreed.")}
              >
                Record what they agreed
              </Button>
            </>
          ) : null}
        </div>
      ) : disagreement ? (
        <p className="text-sm">
          Settled{disagreement.settled ? `: ${disagreement.settled}` : "."}
        </p>
      ) : settings.can_read_leaders && settings.can_edit && !locked ? (
        <Button
          variant="outline"
          disabled={busy}
          onClick={() =>
            act({ leaders_disagree: true }, "Both statements are kept. Ask the leaders to settle it.")
          }
        >
          These statements disagree
        </Button>
      ) : null}
    </section>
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
            <a
              className="font-semibold underline"
              href={reportTabUrl(jobId, row.link_id)}
              target="_blank"
              rel="noopener"
              aria-label={`The report of ${row.candidate_name ?? "this candidate"}, opens in a new tab`}
            >
              {row.candidate_name ?? "Candidate"}
            </a>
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
