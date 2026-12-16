// The conversations client: the REST calls, and how often a chat screen polls.
//
// NO SOCKET, ONE READ PATH (rebuild phase 3, task 3.6)
// The server writes a message to Postgres, and a screen showing a thread
// re-reads its newest page every `MESSAGE_POLL_MS` while the tab is visible
// (`lib/visible-poll.ts`). The same read serves opening a thread, the Refresh
// button and the poll, so there is one way a message reaches a screen. The
// newest page is re-read rather than "messages since the last one held": a
// message's `created_at` is stamped before its transaction commits, so a
// cursor on it could step past a message that committed a moment later, and
// the page also carries delivery statuses that moved since the last read.

import { apiGet, apiPost, apiUpload } from "./api";
import { uploadDirect } from "./direct-upload";

export interface Attachment {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
}

export interface Message {
  id: string;
  conversation_id: string;
  author_party: "recruiter" | "candidate" | "employer_hr" | "system";
  author_user_id: string | null;
  author_name: string | null;
  body: string;
  channel: "chat" | "email";
  delivery_status: string;
  delivery_detail: string | null;
  created_at: string;
  attachments: Attachment[];
}

export interface Conversation {
  id: string;
  kind: "candidate" | "bgv";
  subject: string;
  status: string;
  candidate_id: string | null;
  bgv_verification_id: string | null;
  last_message_at: string | null;
  unread: number;
}

export const openCandidateConversation = (candidateId: string) =>
  apiPost<Conversation>(`/conversations/candidate/${candidateId}`);

export const listMessages = (conversationId: string, limit = 50) =>
  apiGet<Message[]>(`/conversations/${conversationId}/messages?limit=${limit}`);

/**
 * The page before `oldest`. The server pages on the pair (created_at, id), so
 * two messages sharing a timestamp are neither skipped nor repeated; sending
 * the timestamp alone would drop whichever of them sat on the page boundary.
 */
export const listMessagesBefore = (
  conversationId: string,
  before: string,
  beforeId?: string,
) =>
  apiGet<Message[]>(
    `/conversations/${conversationId}/messages?${pageQuery(before, beforeId)}`,
  );

/** How often an open thread is re-read while its tab is visible. A few seconds
 *  late is the accepted cost of having no socket (CLOUD_WORKLOADS group 1). */
export const MESSAGE_POLL_MS = 5_000;

/** An open thread stops polling after this long without a touch, and reads
 *  again on the next one. A forgotten tab must not keep the database awake. */
export const MESSAGE_IDLE_MS = 15 * 60_000;

/** How many messages one history request returns (`DEFAULT_PAGE` server-side).
 *  A page SHORTER than this is the start of the thread. */
export const MESSAGE_PAGE_SIZE = 50;

function pageQuery(before?: string, beforeId?: string): string {
  const params = new URLSearchParams({ limit: String(MESSAGE_PAGE_SIZE) });
  if (before) params.set("before", before);
  if (before && beforeId) params.set("before_id", beforeId);
  return params.toString();
}

// ── The candidate's side ─────────────────────────────────────────────────────
//
// A second set of routes under /conversations/me, never the recruiter's with a
// different cookie: a candidate has no tenant, and the server resolves the
// thread by the candidate id from their own session.

/** One thread as the candidate sees it. `unread` counts the company's messages
 *  the candidate has not opened yet; it goes down when they read the thread. */
export interface CandidateThread {
  id: string;
  subject: string;
  status: string;
  company_name: string | null;
  last_message_at: string | null;
  unread: number;
}

export const listMyThreads = () =>
  apiGet<CandidateThread[]>("/conversations/me");

export const listMyMessages = (
  conversationId: string,
  oldest?: { created_at: string; id: string },
) =>
  apiGet<Message[]>(
    `/conversations/me/${conversationId}/messages?${pageQuery(
      oldest?.created_at,
      oldest?.id,
    )}`,
  );

export const sendMyReply = (
  conversationId: string,
  body: string,
  clientToken: string,
) =>
  apiPost<Message>(`/conversations/me/${conversationId}/messages`, {
    body,
    client_token: clientToken,
  });

export const markMyThreadRead = (conversationId: string) =>
  apiPost<{ ok: boolean }>(`/conversations/me/${conversationId}/read`);

export const myUnreadCount = () =>
  apiGet<{ unread_count: number }>("/conversations/me/unread");

/**
 * Tell the navigation badge that the candidate just read something.
 *
 * The badge lives in the portal layout and the thread in the page beneath it;
 * a window event is the whole coupling between them, so neither imports the
 * other and a page with no badge on screen costs nothing.
 */
export const UNREAD_CHANGED_EVENT = "vivekium:messages-unread-changed";

export function announceUnreadChanged(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(UNREAD_CHANGED_EVENT));
}

/**
 * Two slices of one thread, as one ordered list with no repeats.
 *
 * Used when a page of older messages is prepended and when a refetch of the
 * newest page lands on top of history already loaded. Ordered exactly as the
 * server pages, (created_at, id), so a merge can never reorder what a later
 * "load earlier" will fetch.
 */
export function mergeMessages(current: Message[], incoming: Message[]): Message[] {
  const byId = new Map<string, Message>();
  for (const message of current) byId.set(message.id, message);
  // The incoming copy wins: a delivery status can move after the first read.
  for (const message of incoming) byId.set(message.id, message);
  const order = (x: string, y: string) => (x < y ? -1 : x > y ? 1 : 0);
  return [...byId.values()].sort(
    (a, b) => order(a.created_at, b.created_at) || order(a.id, b.id),
  );
}

export const sendMessage = (
  conversationId: string,
  body: string,
  clientToken: string,
) =>
  apiPost<Message>(`/conversations/${conversationId}/messages`, {
    body,
    client_token: clientToken,
  });

export const markConversationRead = (conversationId: string) =>
  apiPost<{ ok: boolean }>(`/conversations/${conversationId}/read`);

export async function uploadAttachment(
  conversationId: string,
  file: File,
  caption: string,
) {
  // Straight to storage, checked on arrival (task 3.7); the message names it.
  const form = new FormData();
  form.append("upload_id", await uploadDirect("chat-attachment", file));
  form.append("caption", caption);
  return apiUpload<Message>(`/conversations/${conversationId}/attachments`, form);
}

export const attachmentUrl = (attachmentId: string) =>
  apiGet<{ url: string; expires_in: number }>(
    `/conversations/attachments/${attachmentId}/url`,
  );

/**
 * A client token that is stable for one composed message and different for the
 * next one. The server collapses duplicates on it, so a double click, a retry
 * after a lost response and a retried send are one message.
 */
export function newClientToken(): string {
  const random =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  return `c-${random}`.slice(0, 64);
}

// The idempotency token for one composed message lives in
// `lib/composer-token.ts`: one implementation, used by the recruiter's panel
// and the candidate's Messages page alike.

/** Bytes, spelled for a person. Never a raw byte count on screen. */
export function readableSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} bytes`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
