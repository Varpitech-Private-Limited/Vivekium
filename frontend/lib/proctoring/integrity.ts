/**
 * The page's own self-check.
 *
 * Periodically asks the client's own machinery whether the lockdown and
 * focus handlers are still on the page. The answers travel on every
 * heartbeat. A failure opens an episode; when it recovers the client reports
 * INTEGRITY_CHECK_WARNING with the duration, one event per episode, and the
 * notes say that stretch was not checked. An episode that never recovers is
 * carried by the heartbeat, which the server notes once. Nothing here ends
 * the conversation (owner, 2026-12-28).
 *
 * What this cannot do, stated plainly: a candidate who can run code in the
 * page can make every probe answer true. The check catches the machinery
 * failing on its own and the ordinary interference; the server's heartbeat
 * gap and the report's honesty about gaps are the layer behind it.
 */
import type { MonitoringStatus } from "./api";
import type { EventDraft } from "./events";

export interface IntegrityOptions {
  intervalMs: number;
  probe: () => MonitoringStatus;
  onEvent: (draft: EventDraft) => void;
  now?: () => number;
}

export interface IntegrityHandle {
  stop(): void;
  /** The latest probe result, for the heartbeat body. */
  current(): MonitoringStatus;
  /** Run the probe now and apply the episode rules. */
  check(): MonitoringStatus;
}

export function failedParts(status: MonitoringStatus): string[] {
  return (Object.keys(status) as Array<keyof MonitoringStatus>).filter((key) => !status[key]);
}

export function startIntegrityCheck(options: IntegrityOptions): IntegrityHandle {
  const now = options.now ?? Date.now;
  let latest: MonitoringStatus = options.probe();
  let failedSince: number | null = null;

  const check = (): MonitoringStatus => {
    latest = options.probe();
    const failed = failedParts(latest);
    const at = now();
    if (failed.length > 0) {
      failedSince ??= at;
    } else if (failedSince !== null) {
      options.onEvent({
        event_type: "INTEGRITY_CHECK_WARNING",
        duration_ms: Math.round(at - failedSince),
        metadata: {},
      });
      failedSince = null;
    }
    return latest;
  };

  const timer = setInterval(check, options.intervalMs);
  return {
    check,
    current: () => latest,
    stop: () => clearInterval(timer),
  };
}
