// Shapes of /api/v2/vhint. Every grade is a word.
export interface VHintParameter {
  label: string;
  grade: string;
  emphasis: string;
  summary: string;
  probes: string[];
  expected_at_grade?: string;
  sub?: {
    key: string;
    label: string;
    grade: string;
    text: string;
    evidence?: { name: string; status: string }[];
  }[];
  outcomes?: { id: string; text: string; status: string; description: string }[];
}

interface ComparedFact {
  value: string;
  vs_requirement: string;
}

export interface JoinStayLine {
  line: string;
  grade: string;
  paragraph: string;
}

export interface JoinStaySection {
  title: string;
  footnote: string;
  join: JoinStayLine;
  stay: JoinStayLine & {
    own_words: string | null;
    drivers: { key: string; label: string; fit: string }[];
    tenure: { employer: string; from: string; to: string; reason: string; source: string }[];
    next_round_questions: string[];
  };
}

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

/** Under a text listed in `short_sections`, on screen and in the PDF. */
export const SHORT_NOTE = "This part is shorter than our standard.";

export interface VHintReport {
  /** The texts written short of their minimum, by location, such as
   * "overall_summary", "parameters.A.sub.qualification" or "join_paragraph".
   * An older analysis has no list. */
  short_sections?: string[];
  join_stay?: JoinStaySection | null;
  job_id: string;
  job: { title: string; grade: string };
  candidate: { name: string | null };
  date: string;
  lock_status: string;
  overall: {
    phrase: string;
    recommendation: string;
    summary: string;
    focus: string[];
    first_questions: string[];
    must_have_cap_applied: boolean;
  };
  parameters: Record<"A" | "B" | "C" | "D", VHintParameter>;
  qa: Record<string, { question: string; answer: string; v_hint_remark: string }[]>;
  proof: { attached: boolean; note: string | null };
  facts: {
    expected_pay: ComparedFact;
    notice: ComparedFact;
    work_mode_location: ComparedFact;
    current_pay: string;
    documents: Record<string, string>;
    resignation_acceptance: string;
    requirements: { pay_range: string; joining_window: string; work_mode_location: string };
  };
  decision: { choice: string; reason: string | null; at: string } | null;
  can_decide: boolean;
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
  phrase: string;
  grades: Record<"A" | "B" | "C" | "D", string>;
  decision: string | null;
}
