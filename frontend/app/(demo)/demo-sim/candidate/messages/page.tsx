"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { MessagesSquare, Send } from "lucide-react";

import { EmptyState, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { companyReply, findCompany, sendMessage } from "@/lib/demo-sim/actions";
import { moment } from "@/lib/demo-sim/format";
import { act, latency, update } from "@/lib/demo-sim/store";
import type { Thread } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";
import { DemoPage } from "../../_components/demo-shell";
import { useCandidate } from "../../_components/use-candidate";

export default function MessagesPage() {
  return (
    <React.Suspense fallback={<LoadingRows label="Loading your messages" />}>
      <Messages />
    </React.Suspense>
  );
}

function Messages() {
  const { candidate, state } = useCandidate();
  const asked = useSearchParams().get("thread");
  const [chosen, setChosen] = React.useState<string | null>(null);
  const mine = state.threads.filter((thread) => thread.candidateId === candidate.id);
  const open = mine.find((thread) => thread.id === (chosen ?? asked)) ?? mine[0];

  return (
    <DemoPage title="Messages" description="Conversations with the companies you applied to.">
      {open ? (
        <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
          <ul className="divide-y divide-border self-start rounded-xl border border-border bg-surface">
            {mine.map((thread) => (
              <li key={thread.id}>
                <button
                  type="button"
                  aria-pressed={thread.id === open.id}
                  onClick={() => setChosen(thread.id)}
                  className={cn(
                    "w-full px-4 py-3 text-left text-sm hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
                    thread.id === open.id && "bg-secondary",
                  )}
                >
                  <span className={cn("block", thread.unreadByCandidate ? "font-bold" : "font-medium")}>
                    {thread.subject}
                    {thread.unreadByCandidate ? <span className="sr-only"> (unread)</span> : null}
                  </span>
                  <span className="block">{findCompany(state, thread.companyId)?.name}</span>
                </button>
              </li>
            ))}
          </ul>
          <Conversation key={open.id} thread={open} company={findCompany(state, open.companyId)?.name ?? ""} name={candidate.profile.name} />
        </div>
      ) : (
        <EmptyState
          icon={MessagesSquare}
          title="No messages yet"
          description="You can write to a company from any of your applications."
          action={<Button asChild><Link href="/demo-sim/candidate/applications">Go to Applied Jobs</Link></Button>}
        />
      )}
    </DemoPage>
  );
}

function Conversation({ thread, company, name }: { thread: Thread; company: string; name: string }) {
  const [body, setBody] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [typing, setTyping] = React.useState(false);
  const { id, unreadByCandidate } = thread;

  React.useEffect(() => {
    if (!unreadByCandidate) return;
    update((draft) => {
      const row = draft.threads.find((item) => item.id === id);
      if (row) row.unreadByCandidate = false;
    });
  }, [id, unreadByCandidate]);

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    const text = body.trim();
    if (!text || busy) return;
    setBusy(true);
    await act((draft) => sendMessage(draft, id, "candidate", name, text));
    setBody("");
    setBusy(false);
    setTyping(true);
    for (let i = 0; i < 4; i += 1) await latency();
    update((draft) => companyReply(draft, id));
    setTyping(false);
  };

  return (
    <section className="flex flex-col rounded-xl border border-border bg-surface" aria-label={`Conversation about ${thread.subject}`}>
      <header className="border-b border-border px-5 py-4">
        <h2 className="text-subheading font-semibold">{thread.subject}</h2>
        <p className="text-sm">{company}</p>
      </header>
      <ol className="flex-1 space-y-4 p-5" aria-live="polite">
        {thread.messages.length === 0 ? <li className="text-sm">Write the first message to the hiring team.</li> : null}
        {thread.messages.map((message, index) => (
          <li key={index} className={cn("max-w-[85%] rounded-xl px-4 py-3 text-sm", message.from === "candidate" ? "ml-auto bg-brand-600 text-white dark:text-black" : "bg-secondary")}>
            <p className="font-semibold">{message.from === "candidate" ? "You" : message.name}</p>
            <p className="mt-1 whitespace-pre-line leading-6">{message.body}</p>
            <p className="mt-1.5 text-xs">{moment(message.at)}</p>
          </li>
        ))}
        {typing ? <li className="text-sm">The hiring team is writing a reply.</li> : null}
      </ol>
      <form onSubmit={send} className="space-y-3 border-t border-border p-5">
        <Label htmlFor="demo-message">Your message</Label>
        <Textarea id="demo-message" rows={3} maxLength={2000} value={body} onChange={(event) => setBody(event.target.value)} />
        <Button type="submit" disabled={busy || typing || !body.trim()}>
          <Send aria-hidden="true" /> {busy ? "Sending" : "Send message"}
        </Button>
      </form>
    </section>
  );
}
