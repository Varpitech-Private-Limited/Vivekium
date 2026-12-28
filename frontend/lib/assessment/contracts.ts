/**
 * The shared contracts between the interview chat, the answer formats older
 * screens still read, and the proctoring client.
 *
 * ONE bridge through which every answer field reaches proctoring (proctoring
 * spec 4.5). These types are the boundary; the two features are built by
 * different modules against them and neither imports the other's internals.
 *
 * The interview shapes mirror the API contract in
 * docs/architecture/AI_INTERVIEW_DESIGN.md section 5:
 *   InterviewOut         POST links/{id}/start and conversations/{id}/respond
 *   RespondBody          the respond body
 *   DraftBody            the PUT conversations/{id}/draft body
 *   VoiceStreamOut       POST conversations/{id}/voice/stream
 *   VoiceLimitBody       POST conversations/{id}/voice/limit
 *   AnswerBehaviour      schemas AnswerBehaviourIn
 *
 * THE SERVER OWNS THE CLOCK. The interview arrives with its deadline and the
 * server's own "now"; the countdown on screen is a rendering of those two
 * instants and nothing the client measures is ever sent back as time.
 */


export type QuestionType =
  | "evidence_based"
  | "mcq_single"
  | "mcq_multi"
  | "fill_blank"
  | "coding"
  | "short_answer";

/** The two prose formats. Everything else is a structure. */
export const TEXT_TYPES: readonly QuestionType[] = ["evidence_based", "short_answer"];

export function isTextType(type: QuestionType): boolean {
  return TEXT_TYPES.includes(type);
}

export interface McqOptionView {
  id: string;
  text: string;
}

/** The candidate view of an MCQ payload: options in THIS candidate's order,
 *  no correct id anywhere. `select_count` is 1 for a single-answer question,
 *  a number when the candidate is told how many to pick, null for "select all
 *  that apply". */
export interface McqPayloadView {
  options: McqOptionView[];
  select_count: number | null;
}

export interface FillBlankView {
  index: number;
  case_sensitive: boolean;
  /** Sizes the inline input to the expected answer without revealing it. */
  expected_length: number;
}

export interface FillBlankPayloadView {
  /** Each `___` is one blank, in order. */
  template: string;
  blanks: FillBlankView[];
}

export type QuestionPayloadView =
  | McqPayloadView
  | FillBlankPayloadView
  | Record<string, never>;

export interface QuestionOut {
  id: string;
  question_type: QuestionType;
  payload: QuestionPayloadView;
  time_allocation_seconds: number;
}

/** The answer, in the shape the server validates for the question's type. */
export type AnswerPayload =
  | { text: string }
  | { selected_option_id: string }
  | { selected_option_ids: string[] }
  | { values: string[] }
  | { language: string; code: string };

/** What the server measures a turn from. Timings only, never characters. */
export interface AnswerBehaviour {
  keydown_offsets_ms: number[];
  backspace_offsets_ms: number[];
  blocked_action_count: number;
  focus_ms: number;
  mouse_samples: number;
  mouse_path_px: number;
  mouse_idle_ms: number;
  mouse_clicks: number;
  option_click_offsets_ms: number[];
  scroll_events: number;
}

/** Why the server is holding the interview clock still. `generation`: the
 *  next question is being written. `warning`: a proctoring warning is on
 *  screen. */
export type PauseReason = "generation" | "warning";

/**
 * The interview's one clock, as the server computed it at `server_now`.
 *
 * `deadline_at` already includes every pause the server has recorded, so
 * `deadline_at - server_now` is the time left at the instant the response
 * was written. While `paused` is true that difference does not shrink.
 */
export interface InterviewClock {
  deadline_at: string;
  server_now: string;
  remaining_seconds: number;
  paused: boolean;
  pause_reason: PauseReason | null;
}

export type InterviewStatus = "active" | "completed" | "terminated";

export type InterviewMessageKind =
  | "question"
  | "follow_up"
  | "redirect"
  | "warning"
  | "answer"
  | "notice";

/** One line of the chat, verbatim from the server. The client authors none
 *  of it. */
export interface InterviewMessage {
  speaker: "ai" | "candidate";
  kind: InterviewMessageKind;
  text: string;
  /** Invented code to read, never to write, on a code reading question.
   *  Shown so that it cannot be copied. */
  code?: string | null;
}

/** One progress line, as "Must-have needs: 3 of 5 covered". A label, never
 *  a topic. */
export interface CoverageProgress {
  label: string;
  covered: number;
  total: number;
}

/** Seconds to think, to speak and to type for the turn on screen. */
export interface TurnTiming {
  think: number;
  speak: number;
  type: number;
}

export interface InterviewOut {
  conversation_id: string;
  status: InterviewStatus;
  /** How many questions have been asked, this one included. There is no
   *  fixed number of questions. */
  question_number: number;
  /** "Must-have needs: 3 of 5 covered", worded by the server. */
  progress_label: string;
  /** One line per part, with no topic named. */
  coverage_progress: CoverageProgress[];
  turn_timing: TurnTiming | null;
  /** The question on screen waits for Ready; its words arrive empty until
   *  then. Ready opens it and starts its time. */
  awaiting_ready: boolean;
  /** The connection was lost: the new one-time code emailed to the
   *  candidate must be entered before the interview carries on. */
  resume_code_required: boolean;
  /** Seconds since Ready on this turn, as the server counts them. */
  turn_elapsed_seconds: number;
  /** The identity of the turn on screen. Every submission names it, and a
   *  submission naming a turn that is no longer current is refused with a
   *  409 and writes nothing. */
  turn_seq: number;
  turn_kind: "main" | "follow_up" | "redirect";
  /** The next question is being prepared; poll start every 3 s. */
  waiting: boolean;
  messages: InterviewMessage[];
  /** The draft the server holds for the current turn. */
  draft: string | null;
  clock: InterviewClock;
  /** Whether the mic is offered at all (streaming is switched on). */
  voice_input_available: boolean;
  termination_message: string | null;
}

/** How the answer on screen was written. Only `typed` answers feed the
 *  server's typing rules, so words added by voice never count as typing. */
export type InputSource = "typed" | "voice" | "mixed";

/** The body of POST /conversations/{id}/respond. */
export interface RespondBody {
  turn_seq: number;
  answer: string;
  input: InputSource;
  behaviour?: AnswerBehaviour;
}

/** The body of PUT /conversations/{id}/draft. What the server keeps for the
 *  current turn and hands back on reload. */
export interface DraftBody {
  turn_seq: number;
  answer: string;
}

/** POST /conversations/{id}/voice/stream (AI_INTERVIEW_DESIGN section 7):
 *  a Sarvam relay session (primary) or a short lived presigned WebSocket URL
 *  for Amazon Transcribe streaming (fallback). A response without `provider`
 *  is Transcribe. */
export interface TranscribeStreamOut {
  provider?: "transcribe";
  url: string;
  expires_at: string;
  max_seconds: number;
  language_code: string;
  sample_rate: number;
}

export interface SarvamStreamOut {
  provider: "sarvam";
  session_id: string;
  events_url: string;
  /** Single-use; sent as the `X-Voice-Token` header, never in a URL. */
  events_token: string;
  audio_url: string;
  max_seconds: number;
  sample_rate: number;
}

export type VoiceStreamOut = TranscribeStreamOut | SarvamStreamOut;

/** The body of POST voice/stream: empty, or a request for Transcribe after
 *  the relay failed. */
export interface VoiceStreamBody {
  provider?: "transcribe";
}

/** POST /conversations/{id}/voice/limit. */
export interface VoiceLimitBody {
  reason: "aws_limit" | "stream_error" | "sarvam_error";
  code?: string;
}

/** A blocked clipboard or drag action inside an answer field. The same
 *  words the lockdown layer reports, so one attempt reads identically in the
 *  answer's behaviour record and in the session's event log. */
export type BlockedFieldAction = "copy" | "cut" | "paste" | "drop";

/**
 * The hooks an answer field attaches to proctoring (proctoring spec 4.5).
 *
 * Every answer component calls these from its own handlers; it never reads
 * back what they recorded. Only the KEY NAME and the TIME reach the recorder,
 * and the recorder keeps offsets, not names: what was typed is the answer,
 * and the answer is stored separately.
 */
export interface ProctoringFieldHooks {
  onFieldFocus(): void;
  onFieldBlur(): void;
  /** Called on every keydown inside the field with the event's timestamp and
   *  whether it was a deletion (Backspace or Delete). */
  onKeyDown(timeStampMs: number, isDeletion: boolean): void;
  /**
   * A blocked copy, cut, paste or drop on this field. The implementation
   * counts it against this answer AND makes sure the session records one
   * blocked-action proctoring event carrying `kind`, so every attempt reaches
   * the proctoring report whichever layer caught it first. Every caller names
   * the kind it refused, the code editor included.
   */
  onBlockedAction(kind: BlockedFieldAction): void;
  /** A click on an MCQ option, for rapid-fire versus considered selection. */
  onOptionClick(timeStampMs: number): void;
  onScroll(): void;
}

/** Autosave state, rendered by every component the same way. `retrying`
 *  means the latest draft has not reached the server yet and another attempt
 *  is scheduled; it is said rather than hidden, because the server's copy is
 *  what a turn that runs out of time submits. */
export type AutosaveState = "idle" | "saving" | "saved" | "retrying";

/**
 * The common props contract (assessment spec 5.1). One component per format
 * implements exactly this, and the dispatcher passes exactly this.
 */
export interface AnswerComponentProps {
  question: QuestionOut;
  /** The question text the candidate reads. Rendered by the component only
   *  for the fill-blank format, whose prompt frames the template; every other
   *  component receives it for accessibility labels. */
  prompt: string;
  value: AnswerPayload | null;
  onChange(next: AnswerPayload): void;
  disabled: boolean;
  autosave: AutosaveState;
  fieldHooks: ProctoringFieldHooks;
  /** Ctrl/Cmd+Enter submits from any text field. */
  onSubmitShortcut(): void;
}

/**
 * The bridge the assessment player consumes (proctoring spec 8, 9).
 *
 * Provided by `components/proctoring/proctoring-context`, consumed by
 * `components/assessment/assessment-conversation`. The player never talks to
 * the proctoring session directly.
 */
export interface ProctoringBridge {
  /** consenting -> checking -> active -> ended */
  status: "consenting" | "checking" | "active" | "ended";
  sessionId: string | null;
  /** Plain-language reason, when the session has ended. */
  endedMessage: string | null;
  /**
   * True while the notes layer holds the assessment still: the screen asking
   * the candidate back to fullscreen is up (no warning since 2026-12-28). The player freezes its countdown and refuses input while
   * it is true, and re-reads the server's clock the moment it turns false.
   *
   * Optional because the clock does not depend on it: the countdown reaching
   * zero is always checked against the server before anything is submitted,
   * so a bridge that never reports a pause can make the display less exact,
   * never make a turn end early.
   */
  paused?: boolean;
  /** The hooks for the field answering `questionKey`. Creating them starts a
   *  fresh capture for that key; the previous key's capture is kept until
   *  `collectAnswerBehaviour` reads it. */
  fieldHooksFor(questionKey: string): ProctoringFieldHooks;
  /** The recorded timings for the answer being submitted, or null when
   *  nothing was captured. Clears the capture. */
  collectAnswerBehaviour(questionKey: string): AnswerBehaviour | null;
  /** The conversation told us it ended (completed or terminated), so
   *  monitoring can stop and media can be released. */
  onConversationEnded(status: "completed" | "terminated"): void;
  /** The voice capture heard another voice: noted as a fact, once per
   *  answer, and never more than that (section 5, "Fair checks"). */
  noteSecondVoice?(): void;
}
