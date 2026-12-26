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

export interface VHintSettings {
  job_title: string;
  job_grade: string | null;
  emphasis: Record<string, string> | null;
  outcomes: { id?: string; text: string; source?: string }[];
  pay_min_inr: number | null;
  pay_max_inr: number | null;
  joining_window_days: number | null;
  work_mode: string | null;
  work_location: string | null;
  join_stay?: JoinStayInputs;
  kpi_file_attached?: boolean;
  lock_status: string;
  can_edit: boolean;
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
