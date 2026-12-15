"use client";

// Connect the company's own mailbox (Google Workspace or Microsoft 365).
//
// One address in, one button out: the server detects the provider from the
// address, the person signs in at the provider and approves, and the callback
// sends the browser back here with ?mailbox=connected|error. Nothing is
// configured in DNS or email settings. The server decides what may be done
// (`can_manage`, `available`); this renders only that.

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { CheckCircle2, Mail } from "lucide-react";

import { ApiError, apiDelete, apiGet, apiPost } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { EmptyState, InlineError, LoadingRows, Section } from "@/components/page-primitives";

type Provider = "google" | "microsoft";

interface Mailbox {
  id: string;
  provider: Provider;
  email: string;
  display_name: string | null;
  status: "active" | "needs_reauth";
  is_default: boolean;
  reads_replies: boolean;
  needs_reconnect: boolean;
}

interface MailboxList {
  mailboxes: Mailbox[];
  available: Provider[];
  can_manage: boolean;
}

const PROVIDER_NAME: Record<Provider, string> = {
  google: "Google Workspace",
  microsoft: "Microsoft 365",
};
const SETTINGS_PATH = "/org/settings/email";
// shortcut: a loose shape check, the server is the validator (422 sentence is shown).
const LOOKS_LIKE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function MailboxConnectCard() {
  const router = useRouter();
  const params = useSearchParams();
  const [data, setData] = React.useState<MailboxList | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const [banner, setBanner] = React.useState<{ ok: boolean; text: string } | null>(null);
  const bannerRef = React.useRef<HTMLDivElement>(null);

  const [email, setEmail] = React.useState("");
  const [detected, setDetected] = React.useState<{
    email: string;
    provider: Provider | null;
    available: Provider[];
  } | null>(null);
  const [formError, setFormError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [confirmId, setConfirmId] = React.useState<string | null>(null);
  const confirmRef = React.useRef<HTMLButtonElement>(null);
  const detectSeq = React.useRef(0);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      setData(await apiGet<MailboxList>("/mailboxes"));
    } catch (error) {
      setLoadError(
        error instanceof ApiError && error.status === 503
          ? "Company email is not set up on this deployment yet."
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
    if (confirmId) confirmRef.current?.focus();
  }, [confirmId]);

  const detect = React.useCallback(async (address: string) => {
    const value = address.trim();
    if (!LOOKS_LIKE_EMAIL.test(value)) return;
    const seq = ++detectSeq.current;
    setFormError(null);
    try {
      const result = await apiPost<{ provider: Provider | null; available: Provider[] }>(
        "/mailboxes/detect",
        { email: value }
      );
      if (seq === detectSeq.current) setDetected({ email: value, ...result });
    } catch (error) {
      if (seq === detectSeq.current) setFormError(apiErrorMessage(error));
    }
  }, []);

  // Short debounce so a typed address is checked without waiting for blur.
  React.useEffect(() => {
    const timer = setTimeout(() => void detect(email), 700);
    return () => clearTimeout(timer);
  }, [email, detect]);

  const connect = async (address: string, provider: Provider) => {
    setBusy(provider);
    setFormError(null);
    try {
      const { authorization_url } = await apiPost<{ authorization_url: string }>(
        "/mailboxes/connect",
        { email: address, provider }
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
      setConfirmId(null);
      setBanner({ ok: true, text: `${mailbox.email} was disconnected.` });
      await load();
    } catch (error) {
      setBanner({ ok: false, text: apiErrorMessage(error) });
    } finally {
      setBusy(null);
    }
  };

  const canManage = data?.can_manage ?? false;
  const available = data?.available ?? [];
  const shown = detected && detected.email === email.trim() ? detected : null;

  const providerButton = (provider: Provider, address: string, primary: boolean) => {
    const ready = available.includes(provider);
    return (
      <div key={provider} className="space-y-1">
        <Button
          type="button"
          variant={primary ? "default" : "outline"}
          disabled={!ready || busy !== null}
          aria-describedby={ready ? undefined : `unavailable-${provider}`}
          onClick={() => void connect(address, provider)}
        >
          Connect {PROVIDER_NAME[provider]}
        </Button>
        {ready ? null : (
          <p id={`unavailable-${provider}`} className="text-sm text-muted-foreground">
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

      {canManage ? (
        <Section
          title="Connect your hiring mailbox"
          description="You only sign in and approve. There is nothing to configure in DNS or email settings."
          contentClassName="space-y-4"
        >
          <FormField label="Hiring email address" htmlFor="mailbox-email">
            <Input
              id="mailbox-email"
              type="email"
              autoComplete="email"
              maxLength={320}
              value={email}
              placeholder="hiring@yourcompany.com"
              onChange={(e) => {
                setEmail(e.target.value);
                setFormError(null);
              }}
              onBlur={() => void detect(email)}
            />
          </FormField>
          {formError ? <InlineError>{formError}</InlineError> : null}
          {shown ? (
            shown.provider ? (
              providerButton(shown.provider, shown.email, true)
            ) : (
              <div className="space-y-2">
                <p className="text-sm">We could not tell which one your company uses. Choose yours.</p>
                <div className="flex flex-wrap items-start gap-3">
                  {(["google", "microsoft"] as const).map((p) => providerButton(p, shown.email, false))}
                </div>
              </div>
            )
          ) : null}
        </Section>
      ) : null}

      <Section title="Connected mailbox" contentClassName="space-y-3">
        {loadError ? <InlineError>{loadError}</InlineError> : null}
        {!data && !loadError ? <LoadingRows rows={1} label="Loading your mailbox" /> : null}
        {data && !canManage ? (
          <p className="text-sm">Only your company&apos;s Super Admin can connect a mailbox.</p>
        ) : null}
        {data && data.mailboxes.length === 0 ? (
          <EmptyState
            icon={Mail}
            title="No mailbox connected"
            description="Candidate email goes out from the Vivekium mailbox until you connect yours."
            className="py-8"
          />
        ) : null}
        {data?.mailboxes.map((m, index) => (
          <React.Fragment key={m.id}>
            {index > 0 ? <Separator /> : null}
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold">{m.email}</p>
                <p className="text-sm">
                  {PROVIDER_NAME[m.provider]}
                  {" · "}
                  {m.reads_replies ? "Replies are read" : "Replies are not read yet"}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={m.needs_reconnect ? "destructive" : "brand"}>
                  {m.needs_reconnect ? "Reconnect needed" : "Connected"}
                </Badge>
                {canManage && m.needs_reconnect ? (
                  <Button
                    type="button"
                    size="sm"
                    disabled={busy !== null}
                    onClick={() => void connect(m.email, m.provider)}
                  >
                    Reconnect
                  </Button>
                ) : null}
                {canManage ? (
                  confirmId === m.id ? (
                    <>
                      <Button
                        ref={confirmRef}
                        type="button"
                        size="sm"
                        variant="destructive"
                        disabled={busy !== null}
                        onClick={() => void disconnect(m)}
                      >
                        Confirm disconnect
                      </Button>
                      <Button type="button" size="sm" variant="outline" onClick={() => setConfirmId(null)}>
                        Cancel
                      </Button>
                    </>
                  ) : (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={busy !== null}
                      onClick={() => setConfirmId(m.id)}
                    >
                      Disconnect
                    </Button>
                  )
                ) : null}
              </div>
            </div>
          </React.Fragment>
        ))}
      </Section>
    </div>
  );
}
