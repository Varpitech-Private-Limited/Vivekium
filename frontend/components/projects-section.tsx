"use client";

// Projects inside the candidate's validation profile (Project Evidence
// Intelligence, 2026-09-01). Optional by design: a candidate is never forced
// to add one, and the copy says so. The storage promise is served by the
// backend (retention_notice) so this UI can never drift from what the
// pipeline actually does: originals are read and then deleted, only what was
// understood is kept. Nothing here offers a download of an
// original file, because none exists to offer.

import * as React from "react";
import { pollFailure, useVisibleInterval } from "@/lib/visible-poll";
import { FolderGit2, Loader2, Plus, Trash2, Upload } from "lucide-react";

import { apiDelete, apiGet, apiPost, apiUpload } from "@/lib/api";
import { uploadDirect } from "@/lib/direct-upload";
import { apiErrorMessage } from "@/lib/validation-errors";
import { InlineError, LoadingRows } from "@/components/page-primitives";
import { ProjectUnderstoodView, type ProjectUnderstood } from "@/components/project-understood";
import { useToast } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";
import { ConfirmButton } from "@/components/confirm-button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

type ProjectFile = {
  filename: string;
  size_bytes: number;
  family: string;
  label: string;
  supported: boolean;
};

export type Project = {
  id: string;
  name: string;
  description: string;
  repository_url: string | null;
  submission_kind: string;
  status: string;
  status_detail: string | null;
  failure_code: string | null;
  can_retry: boolean;
  files: ProjectFile[];
  understood: ProjectUnderstood | null;
  created_at: string;
  processed_at: string | null;
};

type ProjectLimits = {
  max_projects: number;
  max_files: number;
  max_file_bytes: number;
  max_total_bytes: number;
  max_unpacked_bytes: number;
  description_max_words: number;
  supported_repository_hosts: string[];
};

type ProjectsResponse = {
  retention_notice: string;
  limits: ProjectLimits;
  projects: Project[];
};

const PENDING_STATUSES = new Set(["submitted", "processing"]);

const STATUS_LABELS: Record<string, string> = {
  submitted: "Waiting to be read",
  processing: "Reading",
  persisted: "Read",
  processed: "Read",
  partially_processed: "Read",
  failed_security: "Not accepted",
  failed_extraction: "Could not be read",
  failed_evidence_generation: "Could not be read",
};

/** How long after reading the short summary is still expected. */
const SUMMARY_WAIT_MS = 3 * 60_000;

/** Still changing on the server: being read, or read with its summary coming. */
function isMoving(project: Project): boolean {
  if (PENDING_STATUSES.has(project.status)) return true;
  return (
    project.status === "partially_processed" &&
    project.processed_at !== null &&
    Date.now() - Date.parse(project.processed_at) < SUMMARY_WAIT_MS
  );
}

function countWords(text: string): number {
  return (text.match(/[\w'-]+/g) ?? []).length;
}

export function StatusBadge({ status }: { status: string }) {
  const label = STATUS_LABELS[status] ?? status;
  const pending = PENDING_STATUSES.has(status);
  const failed = status.startsWith("failed");
  return (
    <span
      className={
        "inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium " +
        (failed
          ? "border-destructive/40 text-destructive"
          : pending
            ? "border-border"
            : "border-teal-600/40 text-teal-700 dark:text-teal-300")
      }
    >
      {pending ? <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" /> : null}
      {label}
    </span>
  );
}

export function ProjectsSection() {
  const { toast } = useToast();
  const [data, setData] = React.useState<ProjectsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [showForm, setShowForm] = React.useState(false);
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [repoUrl, setRepoUrl] = React.useState("");
  const [files, setFiles] = React.useState<File[]>([]);
  const [submitting, setSubmitting] = React.useState(false);
  const [progress, setProgress] = React.useState(0);
  const [error, setError] = React.useState<string | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const refresh = React.useCallback(async () => {
    try {
      setData(await apiGet<ProjectsResponse>("/portal/me/projects"));
    } catch (failure) {
      // The section stays usable on a transient fetch failure; the next
      // poll or action re-fetches.
      return pollFailure(failure);
    }
  }, []);

  const load = React.useCallback(() => {
    setLoading(true);
    setLoadError(null);
    return apiGet<ProjectsResponse>("/portal/me/projects")
      .then(setData)
      .catch((failure) => setLoadError(apiErrorMessage(failure)))
      .finally(() => setLoading(false));
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  // S-30: a parse that fails while the candidate is here says so in a pop-up.
  const pendingIds = React.useRef(new Set<string>());
  const [failed, setFailed] = React.useState<Project | null>(null);
  React.useEffect(() => {
    for (const project of data?.projects ?? []) {
      if (PENDING_STATUSES.has(project.status)) pendingIds.current.add(project.id);
      else if (pendingIds.current.delete(project.id) && project.status.startsWith("failed")) {
        setFailed(project);
      }
    }
  }, [data]);

  useVisibleInterval(refresh, 5000, Boolean(data?.projects.some(isMoving)));

  const limits = data?.limits;
  const wordCount = countWords(description);
  const wordLimit = limits?.description_max_words ?? 100;
  const overWordLimit = wordCount > wordLimit;
  const atProjectLimit =
    limits != null && (data?.projects.length ?? 0) >= limits.max_projects;

  const validateSelection = (selected: File[]): string | null => {
    if (!limits) return null;
    if (selected.length > limits.max_files) {
      return `A project can include at most ${limits.max_files} files.`;
    }
    const oversize = selected.find((f) => f.size > limits.max_file_bytes);
    if (oversize) {
      const mb = Math.floor(limits.max_file_bytes / 1024 / 1024);
      return `${oversize.name} is larger than the per-file limit of ${mb} MB.`;
    }
    const total = selected.reduce((sum, f) => sum + f.size, 0);
    if (total > limits.max_total_bytes) {
      const mb = Math.floor(limits.max_total_bytes / 1024 / 1024);
      return `The selected files exceed the total limit of ${mb} MB.`;
    }
    return null;
  };

  const resetForm = () => {
    setName("");
    setDescription("");
    setRepoUrl("");
    setFiles([]);
    setError(null);
    setProgress(0);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const submit = async () => {
    if (!name.trim()) {
      setError("Give the project a name.");
      return;
    }
    if (!description.trim() || overWordLimit) {
      setError(
        overWordLimit
          ? `The description must be ${wordLimit} words or fewer.`
          : "Describe the project in a few sentences."
      );
      return;
    }
    if (files.length === 0 && !repoUrl.trim()) {
      setError("Add a ZIP file or a public GitHub repository link.");
      return;
    }
    const invalid = validateSelection(files);
    if (invalid) {
      setError(invalid);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("name", name.trim());
      form.append("description", description.trim());
      if (repoUrl.trim()) form.append("repository_url", repoUrl.trim());
      // Each file goes straight to storage and is checked on arrival (task
      // 3.7); the project names the uploads. Progress runs across the set.
      for (const [index, file] of files.entries()) {
        const uploadId = await uploadDirect("project-file", file, (percent) =>
          setProgress(Math.round(((index + percent / 100) / files.length) * 100))
        );
        form.append("file_upload_ids", uploadId);
      }
      await apiUpload<Project>("/portal/me/projects", form);
      toast({
        title: "Project added",
        description:
          "We are reading it now. You can add another project meanwhile.",
      });
      resetForm();
      setShowForm(false);
      await refresh();
    } catch (submitError) {
      const message = apiErrorMessage(submitError);
      setError(message);
      toast({
        title: "Could not add the project",
        description: message,
        variant: "destructive",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const retry = async (project: Project) => {
    try {
      await apiPost(`/portal/me/projects/${project.id}/reprocess`);
      await refresh();
    } catch (retryError) {
      toast({
        title: "Could not retry",
        description: apiErrorMessage(retryError),
        variant: "destructive",
      });
    }
  };

  const remove = async (project: Project) => {
    try {
      await apiDelete(`/portal/me/projects/${project.id}`);
      toast({ title: "Project removed" });
      await refresh();
    } catch (removeError) {
      toast({
        title: "Could not remove the project",
        description: apiErrorMessage(removeError),
        variant: "destructive",
      });
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Projects</CardTitle>
        <CardDescription>
          {data?.retention_notice ??
            "Adding projects is optional. Relevant project evidence can strengthen your applications."}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading ? (
          <LoadingRows rows={2} label="Checking your projects" />
        ) : loadError && !data ? (
          <InlineError
            action={
              <Button size="sm" variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          >
            Your projects could not be loaded. {loadError}
          </InlineError>
        ) : (
          <>
            {(data?.projects ?? []).map((project) => (
              <div key={project.id} className="rounded-md border p-3 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2 font-medium">
                    <FolderGit2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="min-w-0 break-words">{project.name}</span>
                  </div>
                  <StatusBadge status={project.status} />
                </div>
                {project.repository_url ? (
                  <p className="mt-1 text-xs [overflow-wrap:anywhere]">
                    {project.repository_url}
                  </p>
                ) : null}
                {project.files.length > 0 ? (
                  <p className="mt-1 text-xs [overflow-wrap:anywhere]">
                    {project.files.map((file) => file.filename).join(", ")}
                  </p>
                ) : null}
                {project.status_detail ? (
                  <p className="mt-1" role="status">
                    {project.status_detail}
                  </p>
                ) : null}
                {project.understood ? (
                  <details className="mt-2">
                    <summary className="cursor-pointer font-medium">
                      What we understood from it
                    </summary>
                    <div className="mt-2 border-t border-border pt-2">
                      <ProjectUnderstoodView value={project.understood} />
                    </div>
                  </details>
                ) : null}
                <div className="mt-2 flex flex-wrap gap-2">
                  {project.can_retry ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => void retry(project)}
                    >
                      Retry
                    </Button>
                  ) : null}
                  <ConfirmButton
                    type="button"
                    size="sm"
                    variant="ghost"
                    className="gap-1 text-destructive"
                    title={`Remove ${project.name}?`}
                    description="What we understood from this project is deleted and employers no longer see it. We do not keep your files, so you would have to add the project again."
                    confirmLabel="Remove"
                    onConfirm={() => void remove(project)}
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Remove
                  </ConfirmButton>
                </div>
              </div>
            ))}

            {!showForm ? (
              <div className="space-y-2">
                {(data?.projects.length ?? 0) === 0 ? (
                  <p className="text-sm">
                    No projects yet. Work from any field counts: code,
                    spreadsheets, reports, slides, designs or drawings. Adding
                    none never counts against you.
                  </p>
                ) : null}
                <Button
                  type="button"
                  variant="outline"
                  className="gap-2"
                  disabled={atProjectLimit}
                  onClick={() => setShowForm(true)}
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  {data?.projects.length ? "Add another project" : "Add project"}
                </Button>
                {atProjectLimit ? (
                  <p className="text-xs">
                    You have reached the maximum of {limits?.max_projects}{" "}
                    projects. Remove one to add another.
                  </p>
                ) : null}
              </div>
            ) : (
              <div className="space-y-3 rounded-md border p-3">
                <div className="space-y-1.5">
                  <label htmlFor="project-name" className="text-sm font-medium">
                    Project name
                  </label>
                  <Input
                    id="project-name"
                    value={name}
                    maxLength={160}
                    disabled={submitting}
                    onChange={(event) => setName(event.target.value)}
                    placeholder="Smart Garage Management System"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    htmlFor="project-description"
                    className="text-sm font-medium"
                  >
                    What it is and what you did
                  </label>
                  <Textarea
                    id="project-description"
                    value={description}
                    rows={4}
                    disabled={submitting}
                    onChange={(event) => setDescription(event.target.value)}
                    placeholder="What the project does, what you built yourself, and what it shows about your skills."
                  />
                  <p
                    className={
                      "text-xs " +
                      (overWordLimit ? "font-medium text-destructive" : "")
                    }
                  >
                    {wordCount} of {wordLimit} words
                  </p>
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="project-repo" className="text-sm font-medium">
                    Public GitHub link
                  </label>
                  <Input
                    id="project-repo"
                    value={repoUrl}
                    disabled={submitting}
                    onChange={(event) => setRepoUrl(event.target.value)}
                    placeholder="https://github.com/you/project"
                  />
                  <p className="text-xs">
                    Give a link, a ZIP file, or both. If your repository is
                    private, download it from GitHub as a ZIP and add the ZIP
                    below. We never ask for your GitHub password.
                  </p>
                </div>
                <div className="space-y-1.5">
                  <label
                    htmlFor="project-files"
                    className="text-sm font-medium"
                  >
                    Project ZIP file
                  </label>
                  <Input
                    ref={fileInputRef}
                    id="project-files"
                    type="file"
                    accept=".zip"
                    disabled={submitting}
                    onChange={(event) => {
                      const selected = Array.from(event.target.files ?? []);
                      setFiles(selected);
                      setError(validateSelection(selected));
                    }}
                  />
                  <p className="text-xs">
                    {limits
                      ? `Up to ${Math.floor(limits.max_file_bytes / 1024 / 1024)} MB. A project that is larger than ${Math.floor(limits.max_unpacked_bytes / 1024 / 1024)} MB once unpacked is refused. `
                      : ""}
                    A file inside it that cannot be read is listed, with the
                    reason, once we have read the project.
                  </p>
                </div>

                {submitting ? (
                  <div className="space-y-1.5">
                    <p className="text-xs" role="status">
                      {files.length === 0 || progress === 100
                        ? "Adding the project"
                        : "Uploading the ZIP file"}
                    </p>
                    {files.length > 0 ? (
                      <progress
                        className="block h-2 w-full accent-violet-600 dark:accent-white"
                        aria-label="Upload progress"
                        max={100}
                        value={progress}
                      />
                    ) : null}
                  </div>
                ) : null}

                {error ? (
                  <p role="alert" className="text-sm font-medium text-destructive">
                    {error}
                  </p>
                ) : null}

                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    className="gap-2"
                    disabled={submitting}
                    onClick={() => void submit()}
                  >
                    <Upload className="h-4 w-4" aria-hidden="true" />
                    {submitting ? "Adding" : "Add project"}
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={submitting}
                    onClick={() => {
                      resetForm();
                      setShowForm(false);
                    }}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            )}
          </>
        )}
      </CardContent>
      <Dialog open={failed !== null} onOpenChange={(open) => !open && setFailed(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{failed?.name} could not be read</DialogTitle>
            <DialogDescription>
              {failed?.status_detail} Retry or remove it: an assessment waits until your
              projects are read.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end gap-2">
            {failed?.can_retry ? (
              <Button
                type="button"
                onClick={() => {
                  void retry(failed);
                  setFailed(null);
                }}
              >
                Try again
              </Button>
            ) : null}
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                if (failed) void remove(failed);
                setFailed(null);
              }}
            >
              Remove project
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
