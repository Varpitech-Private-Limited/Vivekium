"use client";

// Upload Candidate Data Bank (client change, 2026-07-28).
//
// The recruitment team can add up to 25 candidates to a job in one go by
// dropping in their resumes. Those candidates are tagged "Databank" in the
// Type of Procurement column, and from that point on they are treated exactly
// like anyone who applied: same parsing, same embedding, same matching, same
// assessment. The tag is provenance, not a different code path.
//
// Parsing is dispatched, never run in the request, so this returns as soon as
// the files are stored and the ratings fill in afterwards. Meanwhile each
// resume's reading is shown as AI Matching shows its run: the parse's own
// milestones, polled here until every one has ended.

import * as React from "react";
import { Loader2, Upload } from "lucide-react";

import { AiActivityIndicator, useAiActivity } from "@/components/ai-activity";
import { api, apiFetch } from "@/lib/api";
import type { AiActivityPayload } from "@/lib/ai-activity";
import { uploadDirect } from "@/lib/direct-upload";
import { apiErrorMessage } from "@/lib/validation-errors";
import { cn } from "@/lib/utils";
import { useToast } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";

/** The server refuses a 26th file. Say so before the request, not after. */
const MAX_FILES = 25;

interface UploadResult {
  filename: string;
  ok: boolean;
  error?: string | null;
  identified?: boolean;
  profile_id?: string | null;
}

interface Reading {
  profile_id: string;
  activity?: AiActivityPayload | null;
}

/** How often the resumes being read are asked about again. */
export const READING_POLL_MS = 3000;
// shortcut: stops asking after ten minutes even if a reading never started; a
// worker that far behind is the queue's problem, not this screen's.
const MAX_POLLS = 200;

const ENDED = new Set(["done", "error", "cancelled"]);

/** One resume's reading, in the shared activity line. */
function ResumeReading({ filename, activity }: { filename: string; activity?: AiActivityPayload | null }) {
  const view = useAiActivity(activity?.operation_id ?? "");
  const { report } = view;
  React.useEffect(() => {
    report(activity);
  }, [activity, report]);
  return (
    <li className="space-y-0.5">
      <span className="text-xs font-medium">{filename}</span>
      {activity ? (
        <AiActivityIndicator activity={view} />
      ) : (
        <p className="text-xs text-muted-foreground">Waiting to be read.</p>
      )}
    </li>
  );
}

/** The resumes just uploaded, each followed until its reading has ended. */
function ResumeReadings({ jobId, files }: { jobId: string; files: { profileId: string; filename: string }[] }) {
  const [readings, setReadings] = React.useState<Record<string, AiActivityPayload | null | undefined>>({});
  const [polls, setPolls] = React.useState(0);

  const ended =
    files.length > 0 && files.every((f) => ENDED.has(readings[f.profileId]?.state ?? ""));

  React.useEffect(() => {
    if (ended || polls >= MAX_POLLS) return;
    const query = files.map((f) => `profile_id=${encodeURIComponent(f.profileId)}`).join("&");
    const timer = window.setTimeout(() => {
      api<{ readings: Reading[] }>(`/jobs/${jobId}/candidates/databank/reading?${query}`)
        .then((data) =>
          setReadings(Object.fromEntries(data.readings.map((r) => [r.profile_id, r.activity])))
        )
        // A missed poll keeps what is on screen and asks again next time.
        .catch(() => undefined)
        .finally(() => setPolls((count) => count + 1));
    }, READING_POLL_MS);
    return () => window.clearTimeout(timer);
  }, [jobId, files, ended, polls]);

  return (
    <ul aria-label="Resumes being read" className="mt-2 space-y-2">
      {files.map((f) => (
        <ResumeReading key={f.profileId} filename={f.filename} activity={readings[f.profileId]} />
      ))}
    </ul>
  );
}

interface UploadResponse {
  received: number;
  created: number;
  failed: number;
  results: UploadResult[];
}

export function DatabankUpload({
  jobId,
  onUploaded,
  className,
}: {
  jobId: string;
  onUploaded?: () => void;
  className?: string;
}) {
  const { toast } = useToast();
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [busy, setBusy] = React.useState(false);
  const [failures, setFailures] = React.useState<UploadResult[]>([]);
  const [reading, setReading] = React.useState<{ profileId: string; filename: string }[]>([]);

  const upload = async (files: FileList) => {
    if (files.length === 0) return;
    if (files.length > MAX_FILES) {
      toast({
        title: `Too many files`,
        description: `Up to ${MAX_FILES} resumes at a time. You selected ${files.length}.`,
        variant: "destructive",
      });
      return;
    }

    setBusy(true);
    setFailures([]);
    setReading([]);
    try {
      // Each resume goes straight to storage and is checked on arrival (task
      // 3.7). A file the checks refuse is listed with its reason; the others
      // still go through, as one unreadable PDF never discarded the rest.
      const refused: UploadResult[] = [];
      const accepted: string[] = [];
      const body = new FormData();
      for (const file of Array.from(files)) {
        try {
          const uploadId = await uploadDirect("sourced-resume", file);
          accepted.push(file.name);
          body.append("upload_ids", uploadId);
        } catch (failure) {
          refused.push({ filename: file.name, ok: false, error: apiErrorMessage(failure) });
        }
      }
      if (accepted.length === 0) {
        setFailures(refused);
        toast({
          title: `0 of ${files.length} added to the databank`,
          description: `${refused.length} could not be read. See the list below.`,
          variant: "destructive",
        });
        return;
      }
      // A multipart upload cannot go through the JSON helper, so this uses
      // `apiFetch`, which is the same call with the silent refresh attached.
      // A bare `fetch` here answered 401 to any recruiter whose access cookie
      // had lapsed while they were reading the page, and a databank upload is
      // what kicks off resume parsing and matching, so it read as "the AI is
      // broken" rather than as an expired session.
      const res = await apiFetch(`/jobs/${jobId}/candidates/databank`, {
        method: "POST",
        body,
      });
      if (!res.ok) {
        let detail = `Upload failed (${res.status})`;
        try {
          const payload = await res.json();
          detail = apiErrorMessage(payload) || detail;
        } catch {
          // Keep the status-code message.
        }
        throw new Error(detail);
      }
      const data: UploadResponse = await res.json();
      // Partial success is expected and fine: one unreadable PDF must not
      // discard the other twenty-four. The server answers in upload order and
      // the browser knows each file's name.
      const named = (data.results ?? []).map((result, index) => ({
        ...result,
        filename: accepted[index] ?? result.filename,
      }));
      const serverFailures = named.filter((r) => !r.ok);
      setReading(
        named.flatMap((r) => (r.ok && r.profile_id ? [{ profileId: r.profile_id, filename: r.filename }] : []))
      );
      const failed = refused.length + data.failed;
      setFailures([...refused, ...serverFailures]);
      toast({
        title: `${data.created} of ${files.length} added to the databank`,
        description:
          failed > 0
            ? `${failed} could not be read. See the list below.`
            : "Parsing and matching are running now. Ratings appear shortly.",
        variant: data.created === 0 ? "destructive" : undefined,
      });
      if (data.created > 0) onUploaded?.();
    } catch (error) {
      toast({
        title: "Could not upload the resumes",
        description: apiErrorMessage(error),
        variant: "destructive",
      });
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  return (
    <div className={cn("flex flex-wrap items-start gap-3", className)}>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".pdf,.doc,.docx,.txt,.rtf"
        className="hidden"
        onChange={(e) => e.target.files && void upload(e.target.files)}
      />
      <Button
        type="button"
        variant="secondary"
        className="gap-1.5"
        disabled={busy}
        onClick={() => inputRef.current?.click()}
      >
        {busy ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : (
          <Upload className="h-4 w-4" />
        )}
        {busy ? "Uploading" : "Upload Candidate Data Bank"}
      </Button>

      <div className="min-w-[16rem] flex-1">
        <p className="text-xs">
          Up to {MAX_FILES} resumes at a time. They join this job as Databank
          candidates and are parsed, matched and assessed like any other
          applicant.
        </p>
        {failures.length > 0 ? (
          <ul className="mt-2 space-y-1 text-xs">
            {failures.map((f) => (
              <li key={f.filename}>
                <span className="font-medium">{f.filename}</span>
                {f.error ? `: ${f.error}` : ": could not be read"}
              </li>
            ))}
          </ul>
        ) : null}
        {reading.length > 0 ? <ResumeReadings jobId={jobId} files={reading} /> : null}
      </div>
    </div>
  );
}
