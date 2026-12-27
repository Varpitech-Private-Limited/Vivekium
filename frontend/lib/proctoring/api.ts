/**
 * The Conversation notes routes the client calls, and the shapes they
 * exchange. A note never warns the candidate and never ends the conversation
 * (owner, 2026-12-28), so no response carries a warning or an ending.
 *
 * Mirrors `backend/app/schemas/proctoring.py`. The candidate side is EVENTS
 * ONLY: an identifier, a time, a duration, a confidence and a small metadata
 * object. There is no field for a frame, an image, audio or any text a
 * candidate typed. No video device is opened and nothing is recorded.
 */
import { apiGet, apiPost, ApiError } from "@/lib/api";

import type { ClientEventType } from "./catalog";
import { parseClientConfig, type ProctoringClientConfig } from "./config";

const BASE = "/api/v2/proctoring";

/**
 * GET /proctoring/config. The thresholds, and the rules the candidate reads
 * before agreeing. The rules are the SERVER's sentences
 * (`phrasing.candidate_rules`), composed from the same configuration that
 * enforces them, so the screen cannot describe a rule the server is not
 * applying.
 */
export interface ClientConfigOut {
  config: ProctoringClientConfig;
  candidate_rules: string[];
}

export interface DeviceContextIn {
  user_agent: string;
  platform: string;
  screen_count: number | null;
  screen_width: number | null;
  screen_height: number | null;
  hardware_concurrency: number | null;
}

/** The checks before the interview, none for video. A missing microphone
 *  only hides the mic button, so it is reported and never refused. */
export interface SystemCheckIn {
  microphone?: boolean;
  browser_supported: boolean;
  fullscreen_supported: boolean;
}

export interface SessionCreateIn {
  consent: true;
  device_context: DeviceContextIn;
  system_check: SystemCheckIn;
}

export interface SessionOut {
  session_id: string;
  conversation_id: string;
  status: string;
  consented_at: string;
  config: ProctoringClientConfig;
}

export interface EventIn {
  event_type: ClientEventType;
  occurred_at: string;
  duration_ms?: number | null;
  confidence?: number | null;
  question_id?: string | null;
  metadata?: Record<string, unknown>;
}

export interface IngestOut {
  accepted: number;
  status: string;
  refused: string[];
}

/** The page's own self-check: are the lockdown and focus handlers still
 *  installed. */
export interface MonitoringStatus {
  handlers: boolean;
}

export interface HeartbeatIn {
  monitoring: MonitoringStatus;
  /** A random id this page draws once. Two pages heartbeating together are
   *  noted by the server as a second device. */
  page_id: string;
}

export interface HeartbeatOut {
  status: string;
  server_time: string;
  interval_seconds: number;
}

/**
 * The configuration and the candidate rules. Refuses a response without the
 * rules rather than rendering a consent screen with nothing on it: agreeing to
 * rules nobody was shown is not agreement, and a hard-coded copy here would be
 * a second author of sentences the server already owns.
 *
 * The application is named so the server answers with the rules for it.
 */
export async function fetchClientConfig(linkId: string): Promise<ClientConfigOut> {
  const raw = await apiGet<Record<string, unknown>>(`${BASE}/config?link_id=${encodeURIComponent(linkId)}`);
  const rules = raw.candidate_rules;
  if (
    !Array.isArray(rules) ||
    rules.length === 0 ||
    !rules.every((rule) => typeof rule === "string" && rule.trim().length > 0)
  ) {
    throw new Error("What is noted during the conversation could not be loaded. Please try again.");
  }
  return {
    config: parseClientConfig(raw.config),
    candidate_rules: rules as string[],
  };
}

export async function createSession(linkId: string, body: SessionCreateIn): Promise<SessionOut> {
  const session = await apiPost<SessionOut>(`${BASE}/links/${linkId}/session`, body);
  return { ...session, config: parseClientConfig(session.config) };
}

export function postEvents(sessionId: string, events: EventIn[]): Promise<IngestOut> {
  return apiPost<IngestOut>(`${BASE}/sessions/${sessionId}/events`, { events });
}

export function postHeartbeat(sessionId: string, body: HeartbeatIn): Promise<HeartbeatOut> {
  return apiPost<HeartbeatOut>(`${BASE}/sessions/${sessionId}/heartbeat`, body);
}

/** A 409 from any session route: the session is over on the server. */
export function isSessionEnded(error: unknown): error is ApiError {
  return error instanceof ApiError && error.status === 409;
}

/** A request the server refused as malformed. Retrying cannot repair it. */
export function isClientFault(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    error.status >= 400 &&
    error.status < 500 &&
    error.status !== 409 &&
    error.status !== 429
  );
}

/**
 * The Conversation notes of one application, for the hiring team. Mirrors
 * `schemas/proctoring.ProctoringReportOut`. Words only: counts and seconds
 * are spelled out; the only digits are clock times.
 */
export interface ConversationNotesOut {
  candidate: string;
  assessment: string;
  date_line: string;
  outcome: string;
  summary: string;
  findings: {
    screen_browser: string[];
    audio: string[];
    answer_patterns: string[];
  };
  activity_log: { time: string; what_happened: string; how_long: string; what_the_system_did: string }[];
  closing: string;
  monitoring_was_incomplete: boolean;
  generated_at: string;
}

/** GET /proctoring/links/{link_id}/report: the notes, or a 404 while they are not ready. */
export function fetchConversationNotes(linkId: string): Promise<ConversationNotesOut> {
  return apiGet<ConversationNotesOut>(`${BASE}/links/${encodeURIComponent(linkId)}/report`);
}
