"use client";

/**
 * The parts a candidate's table row and narrow-screen card share: the four documents
 * and the menu, the one-line skill results, and the details that open under
 * the row.
 *
 * An action the reader has no permission for is left out. One that is not
 * available YET stays in its place and says why (hover, focus or press), so
 * the buttons line up from row to row and nobody has to guess.
 */

import * as React from "react";
import {
  Check,
  Download,
  FileText,
  Loader2,
  MoreHorizontal,
  Play,
  ScrollText,
  X,
  type LucideIcon,
} from "lucide-react";

import { VivekiumAiMark } from "@/components/brand";
import { downloadFile } from "@/lib/download";
import type { EvidenceTag, RankedCandidate } from "@/lib/types";
import { cn } from "@/lib/utils";
import { EvidenceTags, NEGATIVE_PREFIX, POSITIVE_PREFIX } from "@/components/evidence-tags";
import { ProcurementBadge } from "@/components/procurement-badge";
import { resumeTabUrl } from "@/components/resume-viewer";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useToast } from "@/components/ui/toast";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

type OnRow = (row: RankedCandidate) => void;

/** What a row can open. A missing handler means the reader may not. */
export interface RowHandlers {
  canOpenResume?: boolean;
  onOpenReport?: OnRow;
  canDownloadReport?: boolean;
  onOpenVideo?: OnRow;
  /** The rest of the actions, in menu order. */
  menu: Array<{ label: string; icon: LucideIcon; open: OnRow }>;
}

/** In a table too narrow for the words, each action is its icon alone: a
 *  square, with its name and state in a tooltip and for screen readers. */
const COMPACT = "[@container(max-width:903px)]:w-8 [@container(max-width:903px)]:px-0";
const WORD = "[@container(max-width:903px)]:hidden";
/** A little less room: the words stay and the space around them shrinks. */
const TIGHT = "[@container(min-width:904px)_and_(max-width:1055px)]:gap-1 [@container(min-width:904px)_and_(max-width:1055px)]:px-1.5";
const ACTION = cn("h-8 gap-1.5 px-2 max-lg:h-11 max-lg:w-full", COMPACT, TIGHT);
const NOT_YET = "border-dashed bg-transparent font-normal shadow-none";

/** What an action is, on hover and on keyboard focus. */
function Tip({ text, children }: { text: string; children: React.ReactElement }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent>{text}</TooltipContent>
    </Tooltip>
  );
}

function RowAction({
  icon: Icon,
  label,
  name,
  reason,
  busy = false,
  thinking = false,
  onClick,
}: {
  icon: LucideIcon;
  /** The word on the button. */
  label: string;
  /** What a screen reader hears; starts with the word on the button. */
  name: string;
  /** Why this cannot be opened yet; null when it can. */
  reason?: string | null;
  busy?: boolean;
  /** Vivekium AI is working on what this opens: the animated mark replaces the icon. */
  thinking?: boolean;
  onClick: () => void;
}) {
  const { toast } = useToast();
  const says = reason ? `${name}. ${reason}` : name;
  return (
    <Tip text={says}>
      <Button
        variant="outline"
        size="sm"
        className={cn(ACTION, reason && NOT_YET)}
        aria-label={says}
        aria-disabled={reason ? true : undefined}
        aria-busy={busy || undefined}
        onClick={() => {
          if (busy) return;
          if (reason) toast({ title: `${label} is not available yet`, description: reason });
          else onClick();
        }}
      >
        {busy ? (
          <Loader2 className="animate-spin" aria-hidden="true" />
        ) : thinking ? (
          <VivekiumAiMark size={16} thinking />
        ) : (
          <Icon aria-hidden="true" />
        )}
        <span className={WORD}>{label}</span>
      </Button>
    </Tip>
  );
}

/** Only an assessment taken before the AI interview can have a stored video.
 *  An interview records none, so its row has no Video action at all. */
export const hasStoredVideo = (row: RankedCandidate): boolean => row.video_status === "Ready";

const NO_RESUME = "This candidate has no resume on file.";

export function RowActions({
  row,
  handlers,
  children,
}: {
  row: RankedCandidate;
  handlers: RowHandlers;
  /** One more control in the same grid. */
  children?: React.ReactNode;
}) {
  const { toast } = useToast();
  const [saving, setSaving] = React.useState(false);
  const who = row.full_name;
  const noReport = row.has_report
    ? null
    : row.vhint_report_detail || "There is no V-HINT Analysis for this candidate yet.";
  // A report on its way opens too: the dialog shows it being written.
  const writing = row.vhint_report_status === "Processing";
  const cannotOpen = writing ? null : noReport;
  const resume = row.has_resume
    ? resumeTabUrl({
        profileId: row.profile_id,
        resumeFileName: row.resume_filename,
        resumeMimeType: row.resume_mime_type,
      })
    : null;

  const savePdf = async () => {
    setSaving(true);
    try {
      await downloadFile(`/api/v2/vhint/links/${row.link_id}/pdf`);
    } catch (e) {
      toast({
        title: "The PDF was not downloaded",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      data-row-actions
      className="flex items-center gap-1.5 [@container(max-width:1055px)]:gap-1 max-lg:grid max-lg:grid-cols-2 max-lg:gap-2"
    >
      {!handlers.canOpenResume ? null : resume ? (
        // A real link, so middle-click and "open in new window" work.
        <Tip text={`Resume of ${who}, opens in a new tab`}>
          <Button asChild variant="outline" size="sm" className={ACTION}>
            <a href={resume} target="_blank" rel="noopener" aria-label={`Resume of ${who}, opens in a new tab`}>
              <FileText aria-hidden="true" />
              <span className={WORD}>Resume</span>
            </a>
          </Button>
        </Tip>
      ) : (
        <RowAction
          icon={FileText}
          label="Resume"
          name={`Resume of ${who}`}
          reason={NO_RESUME}
          onClick={() => undefined}
        />
      )}
      {handlers.onOpenReport ? (
        <RowAction
          icon={ScrollText}
          label="V-HINT"
          name={
            writing
              ? `V-HINT Analysis of ${who} is being written. Click to see its progress`
              : `V-HINT Analysis of ${who}`
          }
          reason={cannotOpen}
          thinking={writing}
          onClick={() => handlers.onOpenReport?.(row)}
        />
      ) : null}
      {handlers.canDownloadReport ? (
        <RowAction
          icon={Download}
          label="PDF"
          name={saving ? `PDF for ${who} is downloading` : `PDF of the V-HINT Analysis of ${who}`}
          reason={noReport}
          busy={saving}
          onClick={() => void savePdf()}
        />
      ) : null}
      {handlers.onOpenVideo && hasStoredVideo(row) ? (
        <RowAction
          icon={Play}
          label="Video"
          name={`Stored video of ${who}`}
          onClick={() => handlers.onOpenVideo?.(row)}
        />
      ) : null}
      {handlers.menu.length ? (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 px-0 max-lg:h-11 max-lg:w-full"
              aria-label={`More actions for ${who}`}
            >
              <MoreHorizontal aria-hidden="true" />
              <span className="lg:hidden">More</span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            {handlers.menu.map(({ label, icon: Icon, open }) => (
              <DropdownMenuItem key={label} className="gap-2 max-lg:min-h-11" onSelect={() => open(row)}>
                <Icon className="h-4 w-4" aria-hidden="true" />
                {label}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      ) : null}
      {children}
    </div>
  );
}

type SkillGroup = "must_have" | "nice_to_have";

const inGroup = (row: RankedCandidate, group: SkillGroup | null): EvidenceTag[] =>
  row.evidence_tags.filter((tag) => (tag.skill_group ?? null) === group);

/** What to say where there is no tag to show. */
const noTags = (row: RankedCandidate) =>
  row.ai_match_status === "scored"
    ? "None evidenced"
    : row.ai_match_label
      ? "Not listed"
      : row.ai_match_status_word ?? "Not checked yet";

/** One list of the job's skills on one line, cut short when it does not fit;
 *  the whole line is in its title and in the row's details. */
export function SkillLine({ row, group }: { row: RankedCandidate; group: SkillGroup }) {
  const tags = inGroup(row, group);
  if (tags.length === 0) return <span className="text-xs">{noTags(row)}</span>;
  const say = (tag: EvidenceTag) =>
    `${tag.polarity === "positive" ? POSITIVE_PREFIX : NEGATIVE_PREFIX} ${tag.text}`;
  return (
    <p className="truncate text-xs" title={tags.map(say).join("\n")}>
      {tags.map((tag) => (
        <span key={`${tag.polarity}:${tag.text}`} data-polarity={tag.polarity} className="mr-2.5">
          {tag.polarity === "positive" ? (
            <Check className="mr-0.5 inline h-3.5 w-3.5 text-violet-700" aria-hidden="true" />
          ) : (
            <X className="mr-0.5 inline h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span className="sr-only">
            {tag.polarity === "positive" ? POSITIVE_PREFIX : NEGATIVE_PREFIX}{" "}
          </span>
          {tag.text}
        </span>
      ))}
    </p>
  );
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[8.5rem_minmax(0,1fr)] gap-3 py-1">
      <dt className="font-semibold">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

/** Everything that used to make a row tall. */
export function CandidateDetails({ row, handlers }: { row: RankedCandidate; handlers: RowHandlers }) {
  const lists: Array<[string, EvidenceTag[]]> = [
    ["Must-have skills", inGroup(row, "must_have")],
    ["Nice-to-have skills", inGroup(row, "nice_to_have")],
    ["Experience and role", inGroup(row, null)],
  ];
  const notes = [
    row.applicant_label,
    row.profile_age === "old" ? row.profile_age_label : null,
    row.is_new_candidate ? "New candidate" : null,
    row.archived_at ? "Archived" : null,
  ].filter(Boolean);
  return (
    <div className="grid gap-x-10 gap-y-5 text-xs lg:grid-cols-2">
      <dl className="space-y-3">
        {lists.map(([title, tags]) =>
          tags.length || title !== "Experience and role" ? (
            <div key={title}>
              <dt className="mb-1.5 font-semibold">{title}</dt>
              <dd>{tags.length ? <EvidenceTags tags={tags} /> : noTags(row)}</dd>
            </div>
          ) : null,
        )}
      </dl>
      <dl>
        <Fact label="Source">
          <ProcurementBadge type={row.source_type} label={row.source_type_label} />
          {notes.length ? <span className="mt-1 block">{notes.join(", ")}</span> : null}
        </Fact>
        <Fact label="CTC Match">{row.ctc_match_label ?? "Not stated"}</Fact>
        <Fact label="Notice Period">{row.notice_period_label ?? "Not stated"}</Fact>
        <Fact label="Education">{row.education_match_label ?? "Not stated"}</Fact>
        <Fact label="Background Check">{row.bgv_status_label ?? "Not Started"}</Fact>
        {handlers.onOpenReport ? (
          <Fact label="V-HINT Analysis">
            {row.vhint_report_status === "Processing" ? (
              <span className="inline-flex items-center gap-2">
                <VivekiumAiMark size={16} thinking />
                {row.vhint_report_detail || "The V-HINT Analysis is being written."}
              </span>
            ) : row.has_report ? (
              "Ready to read."
            ) : (
              row.vhint_report_detail || "Not available yet."
            )}
          </Fact>
        ) : null}
        {handlers.onOpenVideo && hasStoredVideo(row) ? (
          <Fact label="Video">{row.video_status_detail || "Stored from an earlier assessment."}</Fact>
        ) : null}
      </dl>
    </div>
  );
}
