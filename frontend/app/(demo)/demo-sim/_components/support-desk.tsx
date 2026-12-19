"use client";

// One support conversation list and reader, used from both sides of the desk.
import * as React from "react";

import { EmptyState, Section } from "@/components/page-primitives";
import { SupportConversation, SupportStatusBadge } from "@/components/support-thread-view";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { moment } from "@/lib/demo-sim/format";
import { useDemo } from "@/lib/demo-sim/store";
import { companyName, replySupport, setSupportStatus, type SupportCase } from "@/lib/demo-sim/workspace";
import { cn } from "@/lib/utils";
import { useRun } from "./workspace";

export function SupportDesk({
  threads,
  side,
  name,
  openId,
  onOpen,
  composer,
  empty,
}: {
  threads: SupportCase[];
  side: "customer" | "staff";
  /** Who a reply is from. */
  name: string;
  openId: string | null;
  onOpen: (id: string) => void;
  /** Shown instead of a conversation, for starting a new one. */
  composer?: React.ReactNode;
  empty: string;
}) {
  const state = useDemo();
  const { busy, run } = useRun();
  const [reply, setReply] = React.useState("");
  const staff = side === "staff";
  // Read from every thread, so answering does not close one its filter no longer matches.
  const thread = state.supportThreads.find((item) => item.id === openId);
  const resolved = thread?.status === "resolved";

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    if (thread && (await run((draft) => replySupport(draft, thread.id, side, name, reply), { title: "Reply sent" }))) setReply("");
  };

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
      <Section title={staff ? "Queue" : "Your conversations"}>
        {threads.length === 0 ? <p className="text-sm">{empty}</p> : null}
        <ul className="space-y-2">
          {threads.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-pressed={item.id === openId}
                onClick={() => {
                  setReply("");
                  onOpen(item.id);
                }}
                className={cn(
                  "w-full space-y-1.5 rounded-lg border border-border p-3 text-left text-sm hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  item.id === openId && "bg-secondary",
                )}
              >
                <span className="block font-semibold">{item.subject}</span>
                {staff ? <span className="block">{companyName(state, item.companyId)}</span> : null}
                <span className="flex flex-wrap items-center gap-2">
                  <SupportStatusBadge status={item.status} staff={staff} />
                  <span className="text-xs">{moment(item.messages.at(-1)?.created_at ?? item.createdAt)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </Section>
      {composer ??
        (thread ? (
          <Section
            title={thread.subject}
            description={
              staff
                ? `${companyName(state, thread.companyId)}, ${thread.assignedTo ? `answered by ${thread.assignedTo}` : "unclaimed"}`
                : `Started ${moment(thread.createdAt)}`
            }
            actions={<SupportStatusBadge status={thread.status} staff={staff} />}
            contentClassName="space-y-6"
          >
            <SupportConversation messages={thread.messages} viewerSide={side} />
            <form onSubmit={send} className="space-y-3">
              <FormField
                label={staff ? "Reply to the customer" : "Reply"}
                htmlFor="support-reply"
                hint={!staff && resolved ? "This conversation is resolved. Replying reopens it." : undefined}
              >
                <Textarea id="support-reply" rows={4} value={reply} onChange={(event) => setReply(event.target.value)} />
              </FormField>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={busy || !reply.trim()}>{busy ? "Sending" : "Send reply"}</Button>
                {staff ? (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={busy}
                    onClick={() =>
                      void run((draft) => setSupportStatus(draft, thread.id, resolved ? "open" : "resolved"), {
                        title: resolved ? "Conversation reopened" : "Marked as resolved",
                      })
                    }
                  >
                    {resolved ? "Reopen" : "Mark resolved"}
                  </Button>
                ) : null}
              </div>
            </form>
          </Section>
        ) : (
          <EmptyState title="Choose a conversation" description={staff ? "Read it and answer it here. Replying claims it." : "Or start a new one."} />
        ))}
    </div>
  );
}
