/**
 * The browser-side thresholds, exactly as the session response carries them.
 *
 * Every number the client's detectors, timers and capture use comes from
 * `SessionOut.config`, which the server projects from ONE frozen
 * `ProctoringConfig` (`services/proctoring/config.CLIENT_FIELDS`). A detector
 * that carried its own confidence threshold would drift from the one the
 * server records against the event, and the report would describe a rule
 * nobody was applying. So no module under `lib/proctoring/` holds a threshold
 * of its own; each takes the figure it needs from this object.
 *
 * `parseClientConfig` refuses a response missing any field rather than
 * substituting a default. A default here is a second copy of a number that
 * lives on the server, and the two would disagree the first time an operator
 * moved one of them.
 *
 * `lib/proctoring/server-contract.test.ts` reads the Python `CLIENT_FIELDS`
 * tuple and asserts `CLIENT_CONFIG_FIELDS` names the same set.
 *
 * `device_glitch_seconds` REPLACED `camera_recovery_seconds` (Phase 3,
 * 2026-09-24). The old figure decided when a dead camera became a Path A
 * termination; a lost device now pauses the assessment instead, and the one
 * number the browser needs is how long a stream may be gone before the loss
 * is reported as one. A drop shorter than that is a glitch and is logged as
 * such; anything longer opens the server's pause. The grace and the pause
 * allowance are NOT here: they arrive as the server's `pause` state (its
 * deadline, its count and its sentence), because the client decides neither.
 */

export const CLIENT_CONFIG_FIELDS = [
  "max_warnings",
  "focus_loss_ignore_under_seconds",
  "display_check_interval_seconds",
  "heartbeat_interval_seconds",
  "integrity_failure_termination_seconds",
  "device_glitch_seconds",
  "mouse_sample_hz",
  "max_keystroke_samples",
  "event_batch_max",
] as const;

export type ClientConfigField = (typeof CLIENT_CONFIG_FIELDS)[number];

export type ProctoringClientConfig = Record<ClientConfigField, number>;

export function parseClientConfig(raw: unknown): ProctoringClientConfig {
  if (!raw || typeof raw !== "object") {
    throw new Error("The monitoring session response carried no configuration.");
  }
  const source = raw as Record<string, unknown>;
  const config: Partial<ProctoringClientConfig> = {};
  for (const field of CLIENT_CONFIG_FIELDS) {
    const value = source[field];
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new Error(`The monitoring configuration is missing "${field}".`);
    }
    config[field] = value;
  }
  return config as ProctoringClientConfig;
}

export const seconds = (value: number): number => value * 1000;
