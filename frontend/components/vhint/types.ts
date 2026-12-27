// Shapes of the V-HINT job settings and candidate list (/api/v2/vhint/jobs).
// The report itself is lib/vhint-report.ts.

/** The manager's answers (V-55). Partial until the lock. */
export interface JoinStayInputs {
  stay_horizon_years?: number;
  needed_by_date?: string;
  max_notice_days?: number;
  notice_buyout_allowed?: boolean;
  notice_buyout_limit_inr?: number | null;
  decision_days_after_final_round?: number;
  role_offer?: Record<string, { level: string; example: string | null }>;
  past_leavers_note?: string | null;
  retention_note?: string | null;
}

/** One of the five agreed results (build document section 3). The target is
 *  the company's: the agents never write one. Never shown to a candidate. */
export interface AgreedResult {
  id?: string;
  /** The measure. */
  text: string;
  definition?: string;
  how_checked?: string;
  result_type?: string;
  target?: string;
  importance?: string;
  source?: string;
}

export interface LeaderStatements {
  label: string;
  lines: string[];
}

export interface VHintSettings {
  job_title: string;
  job_grade: string | null;
  emphasis: Record<string, string> | null;
  outcomes: AgreedResult[];
  pay_min_inr: number | null;
  pay_max_inr: number | null;
  joining_window_days: number | null;
  work_mode: string | null;
  work_location: string | null;
  join_stay?: JoinStayInputs;
  kpi_file_attached?: boolean;
  lock_status: string;
  can_edit: boolean;
  suggested_level?: string | null;
  results_confirmed?: boolean;
  grades_agreed?: boolean;
  ai_skills_importance?: string | null;
  pasted_results_attached?: boolean;
  suggested_capabilities?: string[];
  /** Statements are empty for somebody who may not read leadership input. */
  leaders_disagreement?: { statements: LeaderStatements[]; settled: string | null; is_settled?: boolean } | null;
  leaders?: LeaderStatements[];
  can_read_leaders?: boolean;
  level_definitions?: { level: string; definition: string }[];
  grade_meanings?: { grade: string; meaning: string }[];
  result_types?: string[];
  importance_choices?: string[];
  ai_skills_choices?: string[];
}

export interface VHintListRow {
  link_id: string;
  candidate_name: string | null;
  /** "Available", or a finished assessment whose Analysis is not there yet. */
  status: "Available" | "Processing" | "Not available";
  /** The server's sentence while there is no Analysis. */
  detail: string | null;
  phrase: string | null;
  grades: Record<"A" | "B" | "C" | "D", string> | null;
  decision: string | null;
}
