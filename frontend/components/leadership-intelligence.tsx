"use client";

// Leadership Intelligence (owner spec 2026-09-29, sections 16, 17 and 28),
// which replaced Drishti.
//
// THREE FIELDS PER LEADER (owner 2026-12-20, W-54): goals, requirements, the
// ideal person. A company leader writes them for the whole company, a
// department head for the department the SERVER says is theirs (it is never a
// field here, and the save route refuses one). Every Save is a new version,
// attributed and dated.
//
// THE AI DRAFT IS NEVER SAVED BY ITSELF (rule 37.11). "Generate draft with
// AI" asks the server for a draft, fills the fields, and marks them as an AI
// draft that is NOT saved until the leader presses Save. The sources the
// draft read are listed, from the server's own words.
//
// Nothing here compiles, filters or judges a line: the server does, and after
// a Save the lines it did not use come back with the reason, verbatim.

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { Check, Sparkles } from "lucide-react";

import { VivekiumAiMark } from "@/components/brand";
import { PageHeader } from "@/components/app-shell";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { apiGet, apiPost, apiPut } from "@/lib/api";
import { whenVisible } from "@/lib/visible-poll";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";

export interface DepartmentRef {
  id: string;
  name: string;
}

interface Fields {
  goals: string;
  requirements: string;
  ideal_person: string;
}

export interface LeadershipProfile extends Fields {
  id: string;
  version: number;
  saved_by: string | null;
  saved_at: string;
  lines_not_used: { text: string; reason: string }[];
  used_ai_draft: boolean;
  /** An administrator wrote it while nobody held the role. */
  on_behalf?: boolean;
}

/** A leadership role nobody holds. */
export interface EmptySeat {
  label: string;
  department: DepartmentRef | null;
  /** When something was last saved for the role. Without a `profile`, a leader
   *  wrote it and this reader may not read it. */
  saved_at: string | null;
  profile: LeadershipProfile | null;
}

export interface LeadershipMe {
  can_author: boolean;
  refusal: string | null;
  author_label: string | null;
  /** A department head's department; null for a company leader. */
  department: DepartmentRef | null;
  profile: LeadershipProfile | null;
}

export interface LeadershipDraft {
  status: "pending" | "drafted" | "empty" | "failed";
  fields: Partial<Fields>;
  sources: { key: string; label: string }[];
  message: string | null;
  generated_by_ai: boolean;
}

export interface LeaderEntry {
  label: string;
  name: string;
  department: DepartmentRef | null;
  profile: LeadershipProfile | null;
}

export interface LeadershipCompany {
  company: LeaderEntry[];
  departments: LeaderEntry[];
}

/** The three fields, about the company or about one department. */
function questions(department: string | null): { key: keyof Fields; label: string; hint: string }[] {
  const whose = department ?? "the company";
  return [
    {
      key: "goals",
      label: department ? "Department goals" : "Company goals",
      hint: `Where is ${whose} heading, and what must new people help it achieve?`,
    },
    {
      key: "requirements",
      label: department ? "Department requirements" : "Company requirements",
      hint: department
        ? `What does ${whose} need from its people and future hires?`
        : "What does the company need from everybody it hires, and what standards matter across it?",
    },
    {
      key: "ideal_person",
      label: "The ideal person",
      hint: `What should ${department ? "a" : "any"} person joining ${whose} be able to do, demonstrate or achieve?`,
    },
  ];
}

/** Why a line was not used, in words. Keyed by the server's reason word. */
export const REASON_WORDS: Record<string, string> = {
  protected_attribute:
    "It names a personal characteristic, which can never be a hiring criterion.",
  culture_fit: "It names culture fit, which an assessment cannot judge.",
  not_observable:
    "It describes a quality rather than something a person could be seen doing.",
  too_long: "It is longer than one line may be. Split it into shorter sentences.",
  over_limit: "It is past the number of lines one section may hold.",
};

/** How long the screen waits for a draft before saying it could not be read. */
const DRAFT_POLL_MS = 2000;
const DRAFT_POLL_LIMIT = 45;

const EMPTY: Fields = { goals: "", requirements: "", ideal_person: "" };

function fieldsFrom(profile: LeadershipProfile | null): Fields {
  if (!profile) return EMPTY;
  const { goals, requirements, ideal_person } = profile;
  return { goals, requirements, ideal_person };
}

const dayOf = (at: string) =>
  new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

function seatLine(seat: EmptySeat): string {
  if (seat.profile) return savedLine(seat.profile);
  if (!seat.saved_at) return "Nothing saved yet.";
  return `A leader saved this on ${dayOf(seat.saved_at)}, before leaving the role. You cannot read it. What you write replaces it.`;
}

function savedLine(profile: LeadershipProfile): string {
  return `Version ${profile.version}, saved by ${profile.saved_by ?? "a former team member"}${
    profile.on_behalf ? ", because nobody held the role," : ""
  } on ${dayOf(profile.saved_at)}.`;
}

/** One poll period, then however long the tab stays hidden. */
async function wait(ms: number) {
  await new Promise((resolve) => setTimeout(resolve, ms));
  await whenVisible();
}

export function LeadershipEditor({ me, onSaved }: { me: LeadershipMe; onSaved: (next: LeadershipMe) => void }) {
  const { toast } = useToast();
  const [fields, setFields] = React.useState<Fields>(() => fieldsFrom(me.profile));
  const [draft, setDraft] = React.useState<LeadershipDraft | null>(null);
  const [drafting, setDrafting] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const department = me.department?.name ?? null;

  const generate = async () => {
    setDrafting(true);
    setDraft(null);
    try {
      const { task_id } = await apiPost<{ task_id: string }>("/leadership/me/draft");
      for (let attempt = 0; attempt < DRAFT_POLL_LIMIT; attempt += 1) {
        await wait(DRAFT_POLL_MS);
        const result = await apiGet<LeadershipDraft>(`/leadership/me/draft/${task_id}`);
        if (result.status === "pending") continue;
        setDraft(result);
        if (result.status === "drafted") {
          setFields((current) => ({ ...current, ...result.fields }));
        }
        return;
      }
      setDraft({
        status: "failed",
        fields: {},
        sources: [],
        message: "The draft could not be read in time. Write it yourself, or try again.",
        generated_by_ai: false,
      });
    } catch (error) {
      toast({
        title: "The draft could not be started",
        description: error instanceof Error ? error.message : undefined,
        variant: "destructive",
      });
    } finally {
      setDrafting(false);
    }
  };

  const save = async () => {
    setSaving(true);
    try {
      const next = await apiPut<LeadershipMe>("/leadership/me", {
        ...fields,
        ai_draft_sources:
          draft?.status === "drafted" ? draft.sources.map((source) => source.key) : null,
      });
      setDraft(null);
      setFields(fieldsFrom(next.profile));
      onSaved(next);
      toast({ title: "Leadership Intelligence saved" });
    } catch (error) {
      toast({
        title: "Not saved",
        description: error instanceof Error ? error.message : undefined,
        variant: "destructive",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {department ? `What ${department} needs` : "What the company needs"}
        </CardTitle>
        <CardDescription>
          Your words are used to rank candidates and to write and score their
          assessments. Candidates can apply before you write; AI Matching waits
          for it.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" variant="outline" onClick={generate} disabled={drafting || saving}>
            {drafting ? (
              <VivekiumAiMark size={16} thinking className="mr-2" />
            ) : (
              <Sparkles className="mr-2 h-4 w-4" aria-hidden="true" />
            )}
            {drafting ? "Drafting" : "Generate draft with AI"}
          </Button>
          {draft?.status === "drafted" ? (
            <Badge variant="outline" data-testid="ai-draft-badge">
              AI draft, not saved
            </Badge>
          ) : null}
        </div>

        {draft && draft.status !== "drafted" && draft.message ? (
          <p role="status" className="text-sm">
            {draft.message}
          </p>
        ) : null}

        {draft && draft.sources.length > 0 ? (
          <div className="rounded-lg border p-3 text-sm" data-testid="draft-sources">
            <p className="font-medium">Draft prepared using:</p>
            <ul className="mt-1 space-y-1">
              {draft.sources.map((source) => (
                <li key={source.key} className="flex items-center gap-2">
                  <Check className="h-4 w-4 text-violet-700" aria-hidden="true" />
                  {source.label}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {questions(department).map(({ key, label, hint }) => (
          <Field
            key={key}
            id={`leadership-${key}`}
            label={label}
            hint={hint}
            value={fields[key]}
            onChange={(value) => setFields((current) => ({ ...current, [key]: value }))}
          />
        ))}

        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" onClick={save} disabled={saving || drafting}>
            {saving ? "Saving" : "Save"}
          </Button>
          {me.profile ? <p className="text-sm">{savedLine(me.profile)}</p> : null}
        </div>

        {me.profile && me.profile.lines_not_used.length > 0 ? (
          <div className="rounded-lg border p-3 text-sm" data-testid="lines-not-used">
            <p className="font-medium">Lines not used in hiring</p>
            <p className="mt-1">
              These were saved with your version but are not used for ranking or
              assessments. Rewrite each as something a person could be seen doing.
            </p>
            <ul className="mt-2 space-y-2">
              {me.profile.lines_not_used.map((line, index) => (
                <li key={`${index}-${line.text}`}>
                  <span className="font-medium">&ldquo;{line.text}&rdquo;</span>{" "}
                  {REASON_WORDS[line.reason] ?? line.reason}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

/** Input for the leadership roles nobody holds, by an administrator. The server
 *  refuses a role somebody holds, and the version keeps who wrote it. */
export function EmptySeats({
  seats,
  first,
  onSaved,
}: {
  seats: EmptySeat[];
  /** The role to open: a department id, or "company". From the checklist's link. */
  first: string | null;
  onSaved: (seats: EmptySeat[]) => void;
}) {
  const idOf = (seat: EmptySeat) => seat.department?.id ?? "company";
  const [open, setOpen] = React.useState<string | null>(first);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Roles nobody holds</CardTitle>
        <CardDescription>
          AI Matching needs this input. You can write it on behalf of the role; your name stays on
          the record, and a leader who joins later replaces it with their own.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {seats.map((seat) => (
          <section
            key={idOf(seat)}
            aria-label={seat.label}
            className="space-y-4 rounded-xl border border-border p-4"
          >
            <div className="flex flex-wrap items-center gap-3">
              <div className="min-w-0">
                <h3 className="font-semibold">{seat.label}</h3>
                <p className="text-sm">{seatLine(seat)}</p>
              </div>
              {open === idOf(seat) ? null : (
                <Button
                  type="button"
                  variant="outline"
                  className="ml-auto"
                  onClick={() => setOpen(idOf(seat))}
                >
                  {seat.profile ? "Edit on their behalf" : "Write on their behalf"}
                </Button>
              )}
            </div>
            {open === idOf(seat) ? (
              <EmptySeatForm
                seat={seat}
                onSaved={(next) => {
                  setOpen(null);
                  onSaved(next);
                }}
                onCancel={() => setOpen(null)}
              />
            ) : null}
          </section>
        ))}
      </CardContent>
    </Card>
  );
}

function EmptySeatForm({
  seat,
  onSaved,
  onCancel,
}: {
  seat: EmptySeat;
  onSaved: (seats: EmptySeat[]) => void;
  onCancel: () => void;
}) {
  const { toast } = useToast();
  const [fields, setFields] = React.useState<Fields>(() => fieldsFrom(seat.profile));
  const [saving, setSaving] = React.useState(false);
  const save = async () => {
    setSaving(true);
    try {
      const next = await apiPut<{ seats: EmptySeat[] }>("/leadership/on-behalf", {
        ...fields,
        department_id: seat.department?.id ?? null,
      });
      toast({ title: `Saved on behalf of: ${seat.label}` });
      onSaved(next.seats);
    } catch (error) {
      toast({
        title: "Not saved",
        description: error instanceof Error ? error.message : undefined,
        variant: "destructive",
      });
      setSaving(false);
    }
  };
  return (
    <div className="space-y-5">
      {questions(seat.department?.name ?? null).map(({ key, label, hint }) => (
        <Field
          key={key}
          id={`seat-${seat.department?.id ?? "company"}-${key}`}
          label={label}
          hint={hint}
          value={fields[key]}
          onChange={(value) => setFields((current) => ({ ...current, [key]: value }))}
        />
      ))}
      <div className="flex flex-wrap gap-3">
        <Button type="button" onClick={() => void save()} disabled={saving}>
          {saving ? "Saving" : "Save on their behalf"}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function Field({
  id,
  label,
  hint,
  value,
  onChange,
}: {
  id: string;
  label: string;
  hint: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <p id={`${id}-hint`} className="text-sm">{hint}</p>
      <Textarea id={id} aria-describedby={`${id}-hint`} rows={5} value={value} onChange={(event) => onChange(event.target.value)} />
    </div>
  );
}

function Leader({ entry }: { entry: LeaderEntry }) {
  const department = entry.department?.name ?? null;
  return (
    <section className="space-y-3 rounded-xl border border-border p-4">
      <div>
        <h3 className="font-semibold">
          {[entry.name, entry.label, department].filter(Boolean).join(", ")}
        </h3>
        <p className="text-sm">
          {entry.profile ? savedLine(entry.profile) : "Nothing saved yet."}
        </p>
      </div>
      {entry.profile
        ? questions(department).map(({ key, label }) =>
            entry.profile?.[key] ? (
              <div key={key}>
                <p className="type-eyebrow">{label}</p>
                <p className="whitespace-pre-line text-sm">{entry.profile[key]}</p>
              </div>
            ) : null
          )
        : null}
    </section>
  );
}

export function LeadershipOverview({ company, canEdit }: { company: LeadershipCompany; canEdit: boolean }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Across the company</CardTitle>
        <CardDescription>
          What every leader last saved. Each leader edits only their own.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <ReadOnlyNotice
          canEdit={canEdit}
          resource="Leadership Intelligence"
          message="Leadership Intelligence is written by your company's leaders and department heads. You can read what they saved."
        />
        {(
          [
            ["Company leaders", company.company],
            ["Department heads", company.departments],
          ] as const
        ).map(([title, entries]) => (
          <div key={title} className="space-y-3">
            <h2 className="text-subheading">{title}</h2>
            {entries.length === 0 ? (
              <p className="text-sm">
                None on your team yet. Your Super Admin adds them on the
                Hiring Team page.
              </p>
            ) : (
              entries.map((entry, index) => (
                <Leader key={index} entry={entry} />
              ))
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

export function LeadershipIntelligencePage() {
  const { can } = usePermissions();
  const canAuthor = can(CAP.authorLeadershipIntelligence);
  const canView = can(CAP.viewLeadershipIntelligence);
  const canComplete = can(CAP.completeEvaluationInputs);
  const wanted = useSearchParams().get("for");
  const [seats, setSeats] = React.useState<EmptySeat[]>([]);
  const [me, setMe] = React.useState<LeadershipMe | null>(null);
  const [company, setCompany] = React.useState<LeadershipCompany | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setError(null);
    try {
      const [mine, overview, empty] = await Promise.all([
        canAuthor ? apiGet<LeadershipMe>("/leadership/me") : Promise.resolve(null),
        canView ? apiGet<LeadershipCompany>("/leadership/company") : Promise.resolve(null),
        canComplete
          ? apiGet<{ seats: EmptySeat[] }>("/leadership/on-behalf")
          : Promise.resolve({ seats: [] }),
      ]);
      setSeats(empty.seats);
      setMe(mine);
      setCompany(overview);
    } catch (failure) {
      // A failed read is never rendered as an empty answer.
      setError(failure instanceof Error ? failure.message : "Leadership Intelligence could not be loaded.");
    }
  }, [canAuthor, canView, canComplete]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const refreshOverview = React.useCallback(async () => {
    if (!canView) return;
    setCompany(await apiGet<LeadershipCompany>("/leadership/company"));
  }, [canView]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leadership Intelligence"
        description="What your leaders need from the people you hire. It shapes how candidates are ranked and assessed."
      />
      {error ? (
        <p role="alert" className="text-sm">
          {error}
        </p>
      ) : null}
      {me && me.can_author ? (
        <LeadershipEditor
          me={me}
          onSaved={(next) => {
            setMe(next);
            void refreshOverview().catch(() => undefined);
          }}
        />
      ) : null}
      {me && !me.can_author && me.refusal ? <p className="text-sm">{me.refusal}</p> : null}
      {seats.length > 0 ? (
        <EmptySeats
          seats={seats}
          first={wanted}
          onSaved={(next) => {
            setSeats(next);
            void refreshOverview().catch(() => undefined);
          }}
        />
      ) : null}
      {company ? <LeadershipOverview company={company} canEdit={canAuthor} /> : null}
    </div>
  );
}
