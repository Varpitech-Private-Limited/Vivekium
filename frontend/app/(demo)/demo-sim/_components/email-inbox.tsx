"use client";

// The simulated mailbox. Give it the emails one person would see.
import * as React from "react";
import Link from "next/link";
import { Mail } from "lucide-react";

import { Logo } from "@/components/brand";
import { EmptyState } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TEMPLATE_LABELS, renderEmail } from "@/lib/demo-sim/emails";
import { moment } from "@/lib/demo-sim/format";
import { update } from "@/lib/demo-sim/store";
import type { DemoEmail } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";

export function EmailPreview({ email }: { email: DemoEmail }) {
  const body = renderEmail(email);
  return (
    <article className="rounded-2xl border border-border bg-secondary p-4 sm:p-8" aria-label={body.subject}>
      <dl className="mx-auto max-w-xl space-y-1 pb-5 text-sm">
        <div><dt className="inline font-semibold">From: </dt><dd className="inline">{email.from}</dd></div>
        <div><dt className="inline font-semibold">To: </dt><dd className="inline break-all">{email.toName}, {email.to}</dd></div>
        <div><dt className="inline font-semibold">Subject: </dt><dd className="inline">{body.subject}</dd></div>
        <div><dt className="inline font-semibold">Sent: </dt><dd className="inline">{moment(email.at)}</dd></div>
      </dl>
      <div className="mx-auto max-w-xl rounded-2xl border border-border bg-surface p-5 sm:p-8">
        <Logo height={28} />
        <h2 className="mt-6 text-heading font-semibold">{body.heading}</h2>
        <p className="mt-4 text-body">Hello {email.toName},</p>
        {body.paragraphs.map((paragraph, index) => (
          <p key={index} className="mt-3 whitespace-pre-line text-body">{paragraph}</p>
        ))}
        {body.action ? (
          <Button asChild className="mt-6">
            <Link href={body.action.href}>{body.action.label}</Link>
          </Button>
        ) : null}
        <p className="mt-8 border-t border-border pt-4 text-sm">
          Sent by Vivekium for {email.from}. This is a sample email inside a demo. It was never delivered.
        </p>
      </div>
    </article>
  );
}

export function EmailInbox({ emails, showRecipient = false }: { emails: DemoEmail[]; showRecipient?: boolean }) {
  const [openId, setOpenId] = React.useState<string | null>(null);
  const preview = React.useRef<HTMLDivElement>(null);
  const open = emails.find((email) => email.id === openId) ?? null;

  const choose = (email: DemoEmail) => {
    setOpenId(email.id);
    if (!email.read) {
      update((draft) => {
        const row = draft.emails.find((item) => item.id === email.id);
        if (row) row.read = true;
      });
    }
    // On a phone the email opens under the list, so bring it into view.
    requestAnimationFrame(() => preview.current?.scrollIntoView?.({ block: "nearest" }));
  };

  if (emails.length === 0) {
    return <EmptyState icon={Mail} title="No emails yet" description="Every email the product sends in this demo appears here." />;
  }
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
      <ul className="max-h-[60vh] divide-y divide-border overflow-y-auto rounded-2xl border border-border bg-surface lg:max-h-[70vh]">
        {emails.map((email) => (
          <li key={email.id}>
            <button
              type="button"
              onClick={() => choose(email)}
              aria-pressed={email.id === openId}
              className={cn(
                "w-full space-y-1.5 px-4 py-3 text-left text-sm hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
                email.id === openId && "bg-secondary",
              )}
            >
              <span className={cn("block", email.read ? "font-medium" : "font-bold")}>
                {renderEmail(email).subject}
                {email.read ? null : <span className="sr-only"> (unread)</span>}
              </span>
              <span className="block truncate">{showRecipient ? `To ${email.toName}` : `From ${email.from}`}</span>
              <span className="flex items-center justify-between gap-2">
                <Badge variant="outline">{TEMPLATE_LABELS[email.template]}</Badge>
                <span className="text-xs">{moment(email.at)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      <div ref={preview} aria-live="polite">
        {open ? <EmailPreview email={open} /> : <EmptyState icon={Mail} title="Choose an email" description="It opens here exactly as the reader would see it." />}
      </div>
    </div>
  );
}
