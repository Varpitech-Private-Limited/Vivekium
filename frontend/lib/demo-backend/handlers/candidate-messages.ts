// Messages between a candidate and a hiring team: one thread per company and
// role, read from both sides. The hiring team's scripted answer to a
// candidate's message arrives a few seconds later, as a real reply would.
import { getState, update } from "@/lib/demo-sim/store";
import { companyReply, findCompany, sendMessage } from "@/lib/demo-sim/actions";
import type { DemoState, Thread } from "@/lib/demo-sim/types";
import { findStaff } from "@/lib/demo-sim/workspace";
import type { Attachment, Message } from "@/lib/conversations";
import { findUpload, storedBlob } from "../blobs";
import { refuse, route } from "../router";
import { signedIn } from "../session";
import { requireSession } from "./auth";
import { change, field, me, myId, now } from "./candidate-common";

type Kept = Thread["messages"][number] & { attachments?: (Attachment & { key: string })[] };

const REPLY_DELAY_MS = 4_000;

function messageOut(thread: Thread, index: number): Message {
  const message = thread.messages[index] as Kept;
  return {
    id: `${thread.id}~${String(index).padStart(4, "0")}`,
    conversation_id: thread.id,
    author_party: message.from === "company" ? "recruiter" : "candidate",
    author_user_id: null,
    author_name: message.name,
    body: message.body,
    channel: "chat",
    delivery_status: "delivered",
    delivery_detail: null,
    created_at: message.at,
    attachments: (message.attachments ?? []).map(({ key: _key, ...attachment }) => attachment),
  };
}

/** Messages oldest first, the page before a cursor when one is given. */
function page(thread: Thread, query: URLSearchParams): Message[] {
  const all = thread.messages.map((_, index) => messageOut(thread, index));
  const before = query.get("before");
  const beforeId = query.get("before_id");
  const limit = Number(query.get("limit") ?? 50) || 50;
  const older = before ? all.filter((item) => item.created_at < before || (item.created_at === before && beforeId !== null && item.id < beforeId)) : all;
  return older.slice(-limit);
}

const unreadFor = (thread: Thread, side: "candidate" | "company") => {
  const flagged = side === "candidate" ? thread.unreadByCandidate : thread.unreadByCompany;
  if (!flagged) return 0;
  const from = side === "candidate" ? "company" : "candidate";
  let count = 0;
  for (let i = thread.messages.length - 1; i >= 0 && thread.messages[i].from === from; i -= 1) count += 1;
  return Math.max(count, 1);
};

// ── The candidate's side ────────────────────────────────────────────────────

function myThread(state: DemoState, id: string): Thread {
  const thread = state.threads.find((item) => item.id === id && item.candidateId === myId());
  if (!thread) throw refuse(404, "Conversation not found");
  return thread;
}

route("GET", "/conversations/me", () => {
  const state = getState();
  const id = myId();
  return state.threads
    .filter((thread) => thread.candidateId === id)
    .map((thread) => ({
      id: thread.id,
      subject: thread.subject,
      status: "open",
      company_name: findCompany(state, thread.companyId)?.name ?? null,
      last_message_at: thread.messages.at(-1)?.at ?? null,
      unread: unreadFor(thread, "candidate"),
    }))
    .sort((a, b) => (b.last_message_at ?? "").localeCompare(a.last_message_at ?? ""));
});

route("GET", "/conversations/me/unread", () => {
  const state = getState();
  const id = myId();
  return { unread_count: state.threads.filter((thread) => thread.candidateId === id).reduce((sum, thread) => sum + unreadFor(thread, "candidate"), 0) };
});

route("GET", "/conversations/me/:id/messages", ({ params, query }) => page(myThread(getState(), params.id), query));

route("POST", "/conversations/me/:id/messages", ({ params, body }) => {
  const text = field(null, body, "body");
  if (!text) throw refuse(422, "Write a message before sending it.");
  if (text.length > 4000) throw refuse(422, "Keep a message to 4,000 characters or fewer.");
  const sent = change((draft) => {
    const thread = myThread(draft, params.id);
    sendMessage(draft, thread.id, "candidate", me(draft).profile.name, text);
    return messageOut(thread, thread.messages.length - 1);
  });
  window.setTimeout(() => update((draft) => companyReply(draft, params.id)), REPLY_DELAY_MS);
  return sent;
});

route("POST", "/conversations/me/:id/read", ({ params }) =>
  change((draft) => {
    myThread(draft, params.id).unreadByCandidate = false;
    return { ok: true };
  }),
);

// ── The hiring team's side of the same threads ──────────────────────────────

function staff(state: DemoState) {
  requireSession();
  const who = signedIn();
  const member = who?.portal === "company" ? findStaff(state, who.personaId) : undefined;
  if (!member) throw refuse(403, "Only the hiring team can open this conversation.");
  return member;
}

function teamThread(state: DemoState, id: string): Thread {
  const member = staff(state);
  const thread = state.threads.find((item) => item.id === id && item.companyId === member.companyId);
  if (!thread) throw refuse(404, "Conversation not found");
  return thread;
}

const conversationOut = (thread: Thread) => ({
  id: thread.id,
  kind: "candidate" as const,
  subject: thread.subject,
  status: "open",
  candidate_id: thread.candidateId,
  bgv_verification_id: null,
  last_message_at: thread.messages.at(-1)?.at ?? null,
  unread: unreadFor(thread, "company"),
});

route("POST", "/conversations/candidate/:candidateId", ({ params }) =>
  change((draft) => {
    const member = staff(draft);
    const candidate = draft.candidates.find((item) => item.id === params.candidateId);
    const applications = draft.applications.filter(
      (item) => item.candidateId === params.candidateId && draft.jobs.find((job) => job.id === item.jobId)?.companyId === member.companyId,
    );
    if (!candidate || applications.length === 0) throw refuse(404, "Candidate not found");
    const existing = draft.threads.find((item) => item.candidateId === candidate.id && item.companyId === member.companyId);
    if (existing) return conversationOut(existing);
    const subject = draft.jobs.find((job) => job.id === applications[0].jobId)?.title ?? "Your application";
    const thread: Thread = { id: `thread-${crypto.randomUUID().slice(0, 8)}`, candidateId: candidate.id, companyId: member.companyId, subject, messages: [], unreadByCandidate: false, unreadByCompany: false };
    draft.threads.unshift(thread);
    return conversationOut(thread);
  }),
);

route("GET", "/conversations/:id/messages", ({ params, query }) => page(teamThread(getState(), params.id), query));

route("POST", "/conversations/:id/messages", ({ params, body }) => {
  const text = field(null, body, "body");
  if (!text) throw refuse(422, "Write a message before sending it.");
  return change((draft) => {
    const thread = teamThread(draft, params.id);
    sendMessage(draft, thread.id, "company", staff(draft).name, text);
    return messageOut(thread, thread.messages.length - 1);
  });
});

route("POST", "/conversations/:id/read", ({ params }) =>
  change((draft) => {
    teamThread(draft, params.id).unreadByCompany = false;
    return { ok: true };
  }),
);

route("POST", "/conversations/:id/attachments", ({ params, form }) => {
  const upload = findUpload(field(form, undefined, "upload_id"));
  if (!upload) throw refuse(422, "Attach the file again: this upload was not found.");
  const caption = field(form, undefined, "caption");
  return change((draft) => {
    const thread = teamThread(draft, params.id);
    sendMessage(draft, thread.id, "company", staff(draft).name, caption || `Shared ${upload.filename}`);
    const message = thread.messages.at(-1) as Kept;
    message.attachments = [{ id: upload.id, filename: upload.filename, content_type: upload.contentType, size_bytes: upload.sizeBytes, key: upload.key }];
    return messageOut(thread, thread.messages.length - 1);
  });
});

route("GET", "/conversations/attachments/:id/url", ({ params }) => {
  requireSession();
  const state = getState();
  const who = signedIn();
  const attachment = state.threads
    .filter((thread) => (who?.portal === "candidate" ? thread.candidateId === who.personaId : thread.companyId === findStaff(state, who?.personaId ?? null)?.companyId))
    .flatMap((thread) => thread.messages as Kept[])
    .flatMap((message) => message.attachments ?? [])
    .find((item) => item.id === params.id);
  if (!attachment) throw refuse(404, "Attachment not found");
  const blob = storedBlob(attachment.key);
  if (!blob) throw refuse(410, "The demo keeps an attachment only in the browser tab it was uploaded from.");
  return { url: URL.createObjectURL(blob), expires_in: 300, issued_at: now() };
});
