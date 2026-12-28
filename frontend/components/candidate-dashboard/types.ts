/**
 * The Candidates page panels' wire types (Candidate Evidence, Stage).
 *
 * Kept in this folder rather than appended to `lib/types.ts` for one reason
 * that matters and one that does not. The one that matters: these mirror
 * `backend/app/schemas/dashboard.py` field for field, and a reader checking
 * that the two agree should have one file to open rather than a section of a
 * thousand-line one. The one that does not: `lib/types.ts` is edited by every
 * surface at once.
 *
 * NO NUMBER, AND NO LETTER
 * ------------------------
 * Nothing in these types is a score (D3, CONTRACT C8). Columns 3 and 4 carry a
 * WORD the server chose and a STATE to style by; the numeric ReadyPick Score
 * that spec-doc6 D8 once licensed here is gone, and so is the A / B / C / Hold
 * letter. Nothing in this folder computes a grade, a state or a label from a
 * number: the server sends every word and every spoken label, so a rendering
 * layer cannot invent a verdict during an outage.
 */

import type { ProgressState } from "@/lib/types";

/** The facts a panel needs about the row it was opened from. */
export interface PanelRow {
  job_id: string;
  link_id: string;
  candidate_id: string;
  full_name: string;
  /** COMPANY-JOB-CANDIDATE. A label; it authorises nothing. */
  system_id: string;
  /** Where the candidate stands: extra time is offered only before an assessment starts. */
  progress_state: ProgressState;
}

export interface ProfileDimension {
  dimension: string;
  label: string;
  question: string;
  /** A NAMED rating. There is no score field and there must never be one. */
  rating: string | null;
  rated: boolean;
  insufficient_evidence: boolean;
  evidence_refs: string[];
}

export interface ReadyPickProfile {
  artifact: "ready_pick_profile";
  evaluation_id: string;
  candidate_name: string;
  system_id: string;
  why_this_candidate: string | null;
  dimensions: ProfileDimension[];
  category_ratings: Record<string, string>;
  overall_rating: string | null;
  capped_by_must_have: boolean;
  confidence: string | null;
  insufficient_dimensions: string[];
  authenticity_findings: unknown[];
  open_flags: Array<{ gate: string; blocking: boolean; reasons: string[] }>;
  under_integrity_review: boolean;
  needs_human_review: boolean;
  scorecard_version: number | null;
  evaluated_at: string | null;
  scoring_mode: string | null;
}

export interface StageOptions {
  stage: string | null;
  stage_label: string;
  stored_status: string;
  allowed_transitions: Array<{ status: string; label: string }>;
  can_move: boolean;
  disabled_reason: string | null;
  under_integrity_review: boolean;
}
