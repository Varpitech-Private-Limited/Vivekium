"use client";

// Connect YOUR OWN mailbox (owner 2026-12-21, W-70).
//
// Every company user connects, reconnects and disconnects their own Google or
// Microsoft mailbox. Nothing is typed: the person chooses a provider, signs in
// there as themselves and approves, and the mailbox is the account they signed
// in to. The callback sends the browser back here with ?mailbox=connected|error.
// The server lists only the caller's own connection and says which providers
// this deployment can connect (`available`); this renders only that.

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { CheckCircle2 } from "lucide-react";

import { ApiError, apiDelete, apiGet, apiPost } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { InlineError, LoadingRows, Section } from "@/components/page-primitives";

type Provider = "google" | "microsoft";

interface Mailbox {
  id: string;
  provider: Provider;
  email: string;
  display_name: string | null;
  status: "active" | "needs_reauth";
  reads_replies: boolean;
  needs_reconnect: boolean;
}

interface MailboxList {
  mailboxes: Mailbox[];
  available: Provider[];
}

const PROVIDER_NAME: Record<Provider, string> = {
  google: "Google (Workspace or Gmail)",
  microsoft: "Microsoft (365 or Outlook)",
};
const SETTINGS_PATH = "/org/settings/email";

export function MailboxConnectCard() {
  const router = useRouter();
  const params = useSearchParams();
  const [data, setData] = React.useState<MailboxList | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [banner, setBanner] = React.useState<{ ok: boolean; text: string } | null>(null);
  const bannerRef = React.useRef<HTMLDivElement>(null);
  const [formError, setFormError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [confirming, setConfirming] = React.useState(false);
  const confirmRef = React.useRef<HTMLButtonElement>(null);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      setData(await apiGet<MailboxList>("/mailboxes"));
    } catch (error) {
      setLoadError(
        error instanceof ApiError && error.status === 503
          ? "Mailbox connections are not set up on this deployment yet."
          : apiErrorMessage(error)
      );
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  // Read the callback result once, show it as text (never HTML), then clear the URL.
  const status = params.get("mailbox");
  const reason = params.get("reason");
  const replies = params.get("replies");
  const handled = React.useRef(false);
  React.useEffect(() => {
    if (handled.current) return;
    if (status === "connected") {
      setBanner({
        ok: true,
        text: `Mailbox connected. ${replies === "off" ? "Replies are not read yet." : "Replies are read."}`,
      });
    } else if (status === "error") {
      // The reason arrives in a URL anyone could craft, so a sentence that
      // carries a link or an address is never shown as if the product said it.
      const safe = reason && !/https?:|www\.|@/i.test(reason) ? reason : null;
      setBanner({ ok: false, text: safe || "The mailbox could not be connected." });
    } else {
      return;
    }
    handled.current = true;
    router.replace(SETTINGS_PATH);
  }, [status, reason, replies, router]);

  React.useEffect(() => {
    if (banner) bannerRef.current?.focus();
  }, [banner]);

  React.useEffect(() => {
    if (confirming) confirmRef.current?.focus();
  }, [confirming]);

  const connect = async (provider: Provider) => {
    setBusy(provider);
    setFormError(null);
    try {
      const { authorization_url } = await apiPost<{ authorization_url: string }>(
        "/mailboxes/connect",
        { provider }
      );
      if (!authorization_url.startsWith("https://")) {
        throw new Error("The provider sign-in address was not valid.");
      }
      window.location.href = authorization_url; // full-page redirect, not a popup
    } catch (error) {
      setFormError(apiErrorMessage(error));
      setBusy(null);
    }
  };

  const disconnect = async (mailbox: Mailbox) => {
    setBusy(mailbox.id);
    try {
      await apiDelete(`/mailboxes/${mailbox.id}`);
      setConfirming(false);
      setBanner({ ok: true, text: `${mailbox.email} was disconnected.` });
      await load();
    } catch (error) {
      setBanner({ ok: false, text: apiErrorMessage(error) });
    } finally {
      setBusy(null);
    }
  };

  const available = data?.available ?? [];
  const mine = data?.mailboxes[0] ?? null;

  const providerButton = (provider: Provider) => {
    const ready = available.includes(provider);
    return (
      <div key={provider} className="space-y-1">
        <Button
          type="button"
          variant="outline"
          disabled={!ready || busy !== null}
          aria-describedby={ready ? undefined : `unavailable-${provider}`}
          onClick={() => void connect(provider)}
        >
          Connect {PROVIDER_NAME[provider]}
        </Button>
        {ready ? null : (
          <p id={`unavailable-${provider}`} className="text-sm">
            Not set up on this deployment yet
          </p>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      <div aria-live="polite" role="status">
        {banner ? (
          <div
            ref={bannerRef}
            tabIndex={-1}
            className={
              banner.ok
                ? "flex items-start gap-2 rounded-lg border border-border bg-muted px-3 py-2 text-sm"
                : "flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/5 px-3 py-2 text-sm"
            }
          >
            {banner.ok ? <CheckCircle2 className="mt-1 h-4 w-4 shrink-0" aria-hidden="true" /> : null}
            <span>{banner.text}</span>
          </div>
        ) : null}
      </div>

      <Section
        title="Your mailbox"
        description="Candidate email you send leaves from this mailbox and lands in its Sent folder. Without one, it leaves from the Vivekium address under your company's name. Only you can connect or disconnect it."
        contentClassName="space-y-4"
      >
        {loadError ? <InlineError>{loadError}</InlineError> : null}
        {!data && !loadError ? <LoadingRows rows={1} label="Loading your mailbox" /> : null}
        {data && !mine ? (
          <div className="space-y-3">
            <p className="text-sm">Choose where your mailbox is, then sign in there as yourself.</p>
            <div className="flex flex-wrap items-start gap-3">
              {(["google", "microsoft"] as const).map(providerButton)}
            </div>
          </div>
        ) : null}
        {mine ? (
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">{mine.email}</p>
              <p className="text-sm">
                {PROVIDER_NAME[mine.provider]}
                {" · "}
                {mine.reads_replies ? "Replies are read" : "Replies are not read yet"}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={mine.needs_reconnect ? "destructive" : "brand"}>
                {mine.needs_reconnect ? "Reconnect needed" : "Connected"}
              </Badge>
              <Button
                type="button"
                size="sm"
                variant={mine.needs_reconnect ? "default" : "outline"}
                disabled={busy !== null || !available.includes(mine.provider)}
                onClick={() => void connect(mine.provider)}
              >
                Reconnect
              </Button>
              {confirming ? (
                <>
                  <Button
                    ref={confirmRef}
                    type="button"
                    size="sm"
                    variant="destructive"
                    disabled={busy !== null}
                    onClick={() => void disconnect(mine)}
                  >
                    Confirm disconnect
                  </Button>
                  <Button type="button" size="sm" variant="outline" onClick={() => setConfirming(false)}>
                    Cancel
                  </Button>
                </>
              ) : (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={busy !== null}
                  onClick={() => setConfirming(true)}
                >
                  Disconnect
                </Button>
              )}
            </div>
          </div>
        ) : null}
        {formError ? <InlineError>{formError}</InlineError> : null}
      </Section>
    </div>
  );
}
