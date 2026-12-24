/**
 * The proctoring routes the client calls, and the shapes they exchange.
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
  max_warnings: number;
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
  warnings_used: number;
  max_warnings: number;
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

export interface WarningOut {
  number: number;
  max_warnings: number;
  event_type: string;
  message: string;
  final: boolean;
}

export interface TerminationOut {
  reason_code: string;
  message: string;
}

export interface IngestOut {
  accepted: number;
  warnings_used: number;
  max_warnings: number;
  status: string;
  warning: WarningOut | null;
  termination: TerminationOut | null;
}

/** The page's own self-check: are the lockdown and focus handlers still
 *  installed. */
export interface MonitoringStatus {
  handlers: boolean;
}

export interface HeartbeatIn {
  monitoring: MonitoringStatus;
}

export interface HeartbeatOut {
  status: string;
  warnings_used: number;
  server_time: string;
  interval_seconds: number;
  termination: TerminationOut | null;
}

/**
 * The configuration and the candidate rules. Refuses a response without the
 * rules rather than rendering a consent screen with nothing on it: agreeing to
 * rules nobody was shown is not agreement, and a hard-coded copy here would be
 * a second author of sentences the server already owns.
 *
 * The application is named because an assessment begun before the paper keeps
 * its own rules.
 */
export async function fetchClientConfig(linkId: string): Promise<ClientConfigOut> {
  const raw = await apiGet<Record<string, unknown>>(`${BASE}/config?link_id=${encodeURIComponent(linkId)}`);
  const rules = raw.candidate_rules;
  if (
    !Array.isArray(rules) ||
    rules.length === 0 ||
    !rules.every((rule) => typeof rule === "string" && rule.trim().length > 0)
  ) {
    throw new Error("The assessment rules could not be loaded. Please try again.");
  }
  if (typeof raw.max_warnings !== "number") {
    throw new Error("The monitoring settings could not be loaded. Please try again.");
  }
  return {
    config: parseClientConfig(raw.config),
    max_warnings: raw.max_warnings,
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

/** The warning the candidate just acknowledged. The server measures the
 *  hold from the moment it issued the warning until this call (capped on its
 *  side); the client reports no length of its own. */
export async function acknowledgeWarning(sessionId: string): Promise<void> {
  await apiPost<unknown>(`${BASE}/sessions/${sessionId}/warnings/ack`);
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
