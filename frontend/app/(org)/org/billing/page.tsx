"use client";

// Company Workspace billing: C-11 plans, and a legacy monthly subscription if held.
//
// Four things this page has to get right, because each of them is a question a
// customer will otherwise ask by email:
//
//   * how many credits do I have, in CREDITS, not in the sub-units the ledger
//     stores (60 sub-units is one credit, and nobody should have to know that),
//     and when do they end;
//   * where did this month's credits go: each ready V-HINT report uses 1, 2 or
//     4 credits by job level (final build document, section 11);
//   * which reports wait for credits, and what do I do about it;
//   * which plan suits my hiring, how do I buy it, and where are my invoices.
//
// Reading is gated on `view_billing`, which the three staff roles hold, so a
// recruiter can answer the third question for themselves. Buying credits
// needs `manage_billing`, which the Company Admin holds alone. There is no
// plan changes and cancellation use the manage_billing capability.

import * as React from "react";
import { AlertTriangle, Download } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";

import { API_BASE, ApiError, apiGet, apiPost } from "@/lib/api";
import { demoModeEnabled } from "@/lib/demo-mode";
import { useAuth } from "@/lib/auth-context";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";
import { openOrderCheckout } from "@/lib/razorpay";
import { formatInr } from "@/lib/billing-plans";
import { chosenPlan } from "@/lib/chosen-plan";
import { billingOverview } from "@/lib/shell-events";
import type {
  BillingOverview,
  PlanQuote,
  PlanQuotesResponse,
  CreditPurchaseRow,
  PurchaseCreateResponse,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { PageHeader } from "@/components/app-shell";
import { BillingDetailsForm } from "@/components/billing/billing-details-form";
import { PlanCard } from "@/components/billing/plan-card";
import { PlanFinder } from "@/components/billing/plan-finder";
import {
  CreditStatement,
} from "@/components/billing/credit-statement";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DetailItem,
  ErrorState,
  LoadingRows,
  Section,
} from "@/components/page-primitives";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";


type CurrentPlan = {
  plan_slug: string | null; pending_plan_slug: string | null;
  status: string | null; current_end: string | null;
};
type MonthlyCharge = {
  id: string; plan_slug: string; assessments_granted: number;
  subtotal_inr: number; gst_inr: number; amount_inr: number;
  invoice_number: string; created_at: string;
};

/** Plain-text purchase statuses (directive Part 5 section 7.3): typography,
 *  not colored pills, tells the reader where a purchase stands. */
const PURCHASE_STATUS_LABELS: Record<string, string> = {
  created: "Payment pending",
  pending: "Payment pending",
  paid: "Paid",
  failed: "Failed",
  refunded: "Refunded",
};

/**
 * Same-origin proxied invoice path (directive Part 5 section 7.3). A plain
 * <a download>, not an apiGet: the browser streams the PDF itself, carrying
 * its cookies through the same /api proxy every other call uses.
 */
function invoiceHref(purchaseId: string): string {
  return `${API_BASE}/billing/purchases/${purchaseId}/invoice`;
}

function formatDate(value: string | null): string {
  if (!value) return "Not scheduled";
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/**
 * Sub-units to a credit figure for DISPLAY.
 *
 * The server already sends the rounded string for the balance; this is for the
 * per-event usage numbers, which arrive as raw sub-units so the page can total
 * them without re-parsing decimals.
 */
function toCredits(subunits: number, perCredit: number): string {
  return String(Number((subunits / perCredit).toFixed(2)));
}

export default function BillingPage() {
  // useSearchParams (the plan Buy Now was pressed for) needs a Suspense boundary.
  return (
    <React.Suspense fallback={<LoadingRows rows={5} label="Loading billing" />}>
      <Billing />
    </React.Suspense>
  );
}

function Billing() {
  const router = useRouter();
  const wanted = chosenPlan(useSearchParams());
  const { user } = useAuth();
  const { can } = usePermissions();
  const { toast } = useToast();
  const [data, setData] = React.useState<BillingOverview | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [forbidden, setForbidden] = React.useState(false);

  // Plan purchase state. A failed price read blanks only its own section.
  const [packs, setPacks] = React.useState<PlanQuotesResponse | null>(null);
  const [packsError, setPacksError] = React.useState<string | null>(null);
  const [purchases, setPurchases] = React.useState<CreditPurchaseRow[] | null>(
    null
  );
  const [purchasesError, setPurchasesError] = React.useState<string | null>(null);
  const [payBusy, setPayBusy] = React.useState(false);
  const [currentPlan, setCurrentPlan] = React.useState<CurrentPlan | null>(null);
  const [monthlyCharges, setMonthlyCharges] = React.useState<MonthlyCharge[] | null>(null);
  const [monthlyError, setMonthlyError] = React.useState<string | null>(null);
  const [planBusy, setPlanBusy] = React.useState(false);

  const canManage = can(CAP.manageBilling);
  // A plan id that is not published is ignored: this is then the ordinary page.
  const chosen = packs?.plans.find((plan) => plan.id === wanted) ?? null;
  const fromBuyNow = chosen !== null;
  const plansFirst = fromBuyNow || (wanted !== null && packs === null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      setData(await apiGet<BillingOverview>("/billing/overview"));
    } catch (error) {
      if (error instanceof ApiError && error.status === 403) {
        setForbidden(true);
      } else {
        setLoadError(
          error instanceof Error ? error.message : "Could not load billing."
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  // The low balance alert in the layout shows this page's answer, so it clears
  // with the purchase and reads nothing of its own here.
  React.useEffect(() => {
    if (data) billingOverview.announce(data);
  }, [data]);

  const loadPacks = React.useCallback(async () => {
    setPacksError(null);
    try {
      setPacks(await apiGet<PlanQuotesResponse>("/billing/plans"));
    } catch (error) {
      setPacks(null);
      setPacksError(
        error instanceof Error ? error.message : "Could not load plans."
      );
    }
  }, []);

  const loadPurchases = React.useCallback(async () => {
    setPurchasesError(null);
    try {
      setPurchases(await apiGet<CreditPurchaseRow[]>("/billing/purchases"));
    } catch (error) {
      setPurchases(null);
      setPurchasesError(
        error instanceof Error ? error.message : "Could not load purchases."
      );
    }
  }, []);

  const loadPlans = React.useCallback(async () => {
    setMonthlyError(null);
    try {
      const [current, charges] = await Promise.all([
        apiGet<CurrentPlan>("/billing/monthly/current"),
        apiGet<MonthlyCharge[]>("/billing/monthly/charges"),
      ]);
      setCurrentPlan(current);
      setMonthlyCharges(charges);
    } catch (error) {
      setMonthlyError(
        error instanceof Error ? error.message : "Could not load monthly billing."
      );
    }
  }, []);

  React.useEffect(() => {
    void load();
    void loadPacks();
    void loadPurchases();
    void loadPlans();
  }, [load, loadPacks, loadPurchases, loadPlans]);

  const cancelPlan = React.useCallback(async () => {
    setPlanBusy(true);
    try {
      await apiPost("/billing/monthly/cancel", {});
      await loadPlans();
      toast({ title: "Cancellation scheduled", description: "Your plan ends after the paid billing period. Existing credits keep their expiry dates." });
    } catch (error) {
      toast({ variant: "destructive", title: "Could not cancel", description: error instanceof Error ? error.message : "Try again." });
    } finally { setPlanBusy(false); }
  }, [loadPlans, toast]);

  /**
   * After a payment the server confirmed. A company that came from Buy Now goes
   * on to its company page, its balance read again on the way, and cannot press
   * Buy twice meanwhile. Otherwise refresh everything the payment can have
   * changed: balance, trial availability, invoices.
   */
  const afterPayment = React.useCallback(async () => {
    if (fromBuyNow) {
      await load();
      router.replace("/org");
      return;
    }
    setPayBusy(false);
    await Promise.all([load(), loadPacks(), loadPurchases()]);
  }, [load, loadPacks, loadPurchases, fromBuyNow, router]);

  /**
   * The plan purchase flow (directive Part 5 section 3.3): create the
   * order server-side, collect payment through Razorpay Checkout, then let the
   * SERVER verify the signature. Success is only ever claimed after verify
   * returns OK; the handler firing proves nothing by itself.
   */
  const buyPack = React.useCallback(
    async (plan: PlanQuote) => {
      setPayBusy(true);
      const invoicePlace = fromBuyNow
        ? "on the Billing page, under Purchases and invoices"
        : "under Purchases and invoices below";
      try {
        if (demoModeEnabled()) {
          const overview = await apiPost<BillingOverview>(
            "/billing/demo/purchase",
            { plan_id: plan.id }
          );
          setData(overview);
          toast({
            title: "Credits added",
            description: `Payment confirmed. Your new balance is ${overview.credits.balance_credits} credits. Your GST invoice is ${invoicePlace}.`,
          });
          await afterPayment();
          return;
        }
        const order = await apiPost<PurchaseCreateResponse>(
          "/billing/purchase",
          { plan_id: plan.id }
        );
        if (order.settled) {
          // Payments are off: the server granted the plan, nothing to collect.
          toast({
            title: "Credits added",
            description: `${order.credits} credits were added to your balance. Your invoice is ${invoicePlace}.`,
          });
          await afterPayment();
          return;
        }
        const opened = await openOrderCheckout({
          keyId: order.razorpay_key_id,
          orderId: order.razorpay_order_id,
          amountInr: order.total_inr,
          name: "Vivekium",
          description: `${plan.name} plan, ${order.credits} credits`,
          prefill: {
            email: user?.email ?? undefined,
            name: user?.full_name ?? undefined,
          },
          onSuccess: async (payload) => {
            try {
              const overview = await apiPost<BillingOverview>(
                "/billing/purchase/verify",
                payload
              );
              setData(overview);
              toast({
                title: "Credits added",
                description: `Payment confirmed. Your new balance is ${overview.credits.balance_credits} credits. Your GST invoice is ${invoicePlace}.`,
              });
              await afterPayment();
            } catch (error) {
              toast({
                variant: "destructive",
                title: "We could not confirm that payment",
                description:
                  error instanceof Error
                    ? error.message
                    : "Reload this page in a moment to check its status.",
              });
              setPayBusy(false);
              await Promise.all([load(), loadPacks(), loadPurchases()]);
            }
          },
          onDismiss: () => setPayBusy(false),
        });
        if (!opened) {
          setPayBusy(false);
          toast({
            variant: "destructive",
            title: "Checkout could not open",
            description:
              "Check that your browser is not blocking payment scripts, then retry.",
          });
        }
      } catch (error) {
        setPayBusy(false);
        toast({
          variant: "destructive",
          title: "That did not go through",
          description:
            error instanceof Error ? error.message : "Try again in a moment.",
        });
      }
    },
    [afterPayment, fromBuyNow, load, loadPacks, loadPurchases, toast, user]
  );


  const planCard = (plan: PlanQuote) => (
    <PlanCard
      key={plan.id}
      plan={plan}
      chosen={plan === chosen}
      disabled={!canManage || payBusy}
      onBuy={(picked) => void buyPack(picked)}
    />
  );
  // First on the page for a company that came from Buy Now, else in its usual
  // place. The warning banners scroll to this anchor.
  const plansSection = (
    <div id="billing-plans" className="scroll-mt-24">
      <Section
        title={chosen?.available ? `Pay for the ${chosen.name} plan` : "Buy plans"}
        description={
          canManage
            ? "Each plan shows its price, GST and total before you pay. Credits start once the payment is complete. All features are in every plan."
            : "Ask your Company Admin to buy a plan."
        }
      >
        {packsError ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm">Could not load plans. {packsError}</p>
            <Button variant="outline" onClick={() => void loadPacks()}>
              Try again
            </Button>
          </div>
        ) : !packs ? (
          <LoadingRows rows={2} label="Loading plans" />
        ) : (
          <>
            {chosen ? (
              <div className="mb-6">
                {chosen.available ? (
                  <div className="max-w-md">{planCard(chosen)}</div>
                ) : (
                  <p role="status" className="leading-7">
                    Your company has already used its {chosen.name}. It is available once for each
                    company. Please choose another plan.
                  </p>
                )}
                <h3 className="mt-6 font-semibold">Other plans</h3>
              </div>
            ) : null}
            <div className={cn("grid gap-4 sm:grid-cols-2", chosen ? "xl:grid-cols-4" : "xl:grid-cols-5")}>
              {packs.plans.filter((plan) => plan !== chosen).map(planCard)}
            </div>
            <p className="mt-4 text-sm font-medium">GST is additional, as applicable.</p>
            <div className="mt-6">
              <h3 className="font-semibold">Find the right plan</h3>
              <div className="mt-3">
                <PlanFinder
                  plans={packs.plans}
                  trialAvailable={packs.plans.some((plan) => plan.one_time && plan.available)}
                  renderBuy={(suggested) => (
                    <Button
                      type="button"
                      disabled={!canManage || payBusy}
                      onClick={() => {
                        const plan = packs.plans.find((p) => p.id === suggested.id);
                        if (plan) void buyPack(plan);
                      }}
                    >
                      {suggested.one_time ? "Start Trial" : "Buy Now"}
                    </Button>
                  )}
                />
              </div>
            </div>
          </>
        )}
      </Section>
    </div>
  );

  if (forbidden) {
    return (
      <>
        <PageHeader
          title="Billing"
          description="Your credit balance, what used it, and your purchases."
        />
        <ErrorState
          title="Billing is not part of your access"
          description="Ask your Company Admin to open this page, or to grant you billing visibility."
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Billing"
        description="Your credit balance, what used it, and your purchases."
      />

      {loading ? (
        <LoadingRows rows={5} label="Loading billing" />
      ) : loadError ? (
        <ErrorState
          title="Could not load billing"
          description={loadError}
          action={
            <Button variant="outline" onClick={() => void load()}>
              Try again
            </Button>
          }
        />
      ) : data ? (
        <div className="space-y-6">
          {plansFirst ? plansSection : null}
          {data.credits.in_deficit ? (
            <div
              role="alert"
              className="flex items-start gap-3 rounded-xl border border-border bg-surface p-5"
            >
              <AlertTriangle
                className="mt-0.5 h-5 w-5 shrink-0 text-destructive"
                aria-hidden="true"
              />
              <div className="min-w-0">
                <p className="font-semibold">Your credit balance is below zero</p>
                <p className="mt-1 text-pretty leading-7">
                  {data.credits.deficit_message}
                </p>
                <p className="mt-1 text-sm">
                  Assessments continue, and every candidate profile stays
                  exactly where it is.
                </p>
              </div>
            </div>
          ) : null}

          {/* Two-tier balance warnings (directive Part 5 §4): LOW at 20
              credits, CRITICAL at 10, the critical tier is persistent and
              urgent, and both carry the top-up action directly. */}
          {!data.credits.in_deficit &&
          (data.credits.warning_level ?? 0) > 0 &&
          data.credits.alert_message ? (
            <div
              role="alert"
              className="flex items-start gap-3 rounded-xl border border-border bg-surface p-5"
            >
              <AlertTriangle
                className={
                  (data.credits.warning_level ?? 0) >= 2
                    ? "mt-0.5 h-5 w-5 shrink-0 text-destructive"
                    : "mt-0.5 h-5 w-5 shrink-0 text-warning"
                }
                aria-hidden="true"
              />
              <div className="min-w-0 flex-1">
                <p className="font-semibold">
                  {(data.credits.warning_level ?? 0) >= 2
                    ? "Critical credit balance"
                    : "Credits running low"}
                </p>
                <p className="mt-1 text-pretty leading-7">
                  {data.credits.alert_message}
                </p>
              </div>
              <Button
                variant={(data.credits.warning_level ?? 0) >= 2 ? "default" : "outline"}
                onClick={() =>
                  document
                    .getElementById("billing-plans")
                    ?.scrollIntoView({ behavior: "smooth", block: "start" })
                }
              >
                {(data.credits.warning_level ?? 0) >= 2
                  ? "Buy Plans Now"
                  : "Buy Plans"}
              </Button>
            </div>
          ) : null}

          {/* ── Balance ────────────────────────────────────────────────── */}
          <Section
            title="Credit balance"
            description="Every plan you buy goes into one balance shared across all jobs. A V-HINT report uses 1, 2 or 4 credits by job level, only when it is ready. The credits that end first are used first."
          >
            <dl className="grid gap-6 sm:grid-cols-3">
              <DetailItem label="Credits available">
                <span className="text-2xl font-semibold tabular-nums">
                  {data.credits.available_credits}
                </span>{" "}
                credits
                {Number(data.credits.reserved_credits) > 0
                  ? `. ${data.credits.reserved_credits} more are held by reports being prepared.`
                  : null}
              </DetailItem>
              <DetailItem label="Reports waiting for credits">
                {data.credits.reports_waiting_for_credits ?? 0}
              </DetailItem>
              <DetailItem label="Candidates uploaded this month">
                {data.credits.uploads_this_month ?? 0}. Uploads are free. Fair use applies.
              </DetailItem>
            </dl>
            {(data.credits.reports_waiting_for_credits ?? 0) > 0 ? (
              <p className="mt-4 text-sm">
                Those assessments are complete. Buy a plan and each report is
                prepared automatically.
              </p>
            ) : null}
            {data.credits.lots?.some((lot) => lot.expires_at) && data.credits.lots ? (
              <div className="mt-6">
                <p className="text-sm font-medium">When your credits end</p>
                <ul className="mt-2 space-y-1 text-sm">
                  {data.credits.lots
                    .filter((lot) => lot.expires_at)
                    .map((lot) => (
                      <li key={lot.lot_id} className="tabular-nums">
                        {lot.remaining_credits} credits end on {formatDate(lot.expires_at)}
                      </li>
                    ))}
                </ul>
              </div>
            ) : null}
          </Section>

          {/* ── Usage this month ───────────────────────────────────────── */}
          <Section
            title="This month"
            description="Credits are used only when a V-HINT report is ready: 1 for Entry Level or Junior, 2 for Managerial, 4 for Leadership or CXO. Uploads, matching, assessment emails and unfinished or failed reports use none."
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-border bg-surface p-4">
                <p className="text-sm font-medium">V-HINT reports ready</p>
                <p className="mt-2 text-2xl font-semibold tabular-nums">
                  {toCredits(
                    (data.credits.usage_this_month_subunits.report_ready ?? 0) +
                      (data.credits.usage_this_month_subunits.completed_assessment ?? 0),
                    data.credits.subunits_per_credit
                  )}
                </p>
                <p className="mt-1 text-xs">credits used</p>
              </div>
            </div>
            <div className="mt-6 grid gap-6 sm:grid-cols-3">
              <DetailItem label="Carried over from last month">
                {data.credits.rollover_credits} credits
              </DetailItem>
              <DetailItem label="Added to date">
                {toCredits(
                  data.credits.granted_subunits,
                  data.credits.subunits_per_credit
                )}{" "}
                credits
              </DetailItem>
              <DetailItem label="Used to date">
                {toCredits(
                  data.credits.consumed_subunits,
                  data.credits.subunits_per_credit
                )}{" "}
                credits
              </DetailItem>
            </div>
          </Section>

          {monthlyError ? (
            <div role="alert" className="flex flex-wrap items-center gap-3">
              <p className="text-sm">Could not load monthly billing. {monthlyError}</p>
              <Button variant="outline" onClick={() => void loadPlans()}>
                Try again
              </Button>
            </div>
          ) : null}

          {currentPlan?.status ? (
            <Section
              title="Monthly subscription"
              description="Monthly plans are no longer sold. Your paid period and its credits are unchanged."
            >
              <p className="text-sm">
                Current plan: {currentPlan.plan_slug}. Status: {currentPlan.status}.{" "}
                {currentPlan.current_end ? `Current period ends ${formatDate(currentPlan.current_end)}.` : ""}
              </p>
              {currentPlan.status === "active" && canManage ? (
                <Button variant="outline" className="mt-5" disabled={planBusy} onClick={() => void cancelPlan()}>Cancel at period end</Button>
              ) : null}
            </Section>
          ) : null}

          {plansFirst ? null : plansSection}

          <Section
            title="Billing details"
            description="Your legal name, address, GSTIN and state appear on the GST invoice for every purchase. The state decides whether CGST and SGST or IGST is charged."
          >
            <BillingDetailsForm canManage={canManage} />
          </Section>

          {/* ── Credit statement ───────────────────────────────────────── */}
          {/* Every credit movement, paged from GET /billing/ledger. The
              overview carries only the newest rows, so its newest id is the
              token that sends the statement back to page one when a purchase
              or a verified checkout moves the ledger. */}
          <Section
            title="Credit statement"
            description="Every credit movement on your account, newest first."
          >
            <CreditStatement
              refreshToken={data.recent_ledger[0]?.id ?? "empty"}
            />
          </Section>

          {monthlyCharges && monthlyCharges.length > 0 ? (
            <Section title="Monthly payments and invoices" description="Each paid month grants its completed assessment allowance.">
              <ul className="space-y-3">
                {monthlyCharges.map((charge) => (
                  <li key={charge.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-4">
                    <div>
                      <p className="font-medium">{charge.plan_slug} · {charge.assessments_granted} completed assessments</p>
                      <p className="text-sm text-muted-foreground">{formatDate(charge.created_at)} · {formatInr(charge.subtotal_inr)} + {formatInr(charge.gst_inr)} GST</p>
                    </div>
                    <a className="inline-flex items-center gap-1 text-sm underline" href={`${API_BASE}/billing/monthly/charges/${charge.id}/invoice`} download>
                      <Download className="h-4 w-4" aria-hidden="true" />{charge.invoice_number ?? "Download invoice"}
                    </a>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}

          {/* ── Purchase history (directive Part 5 sections 7.3, 7.4) ──── */}
          {purchasesError ? (
            <div role="alert" className="flex flex-wrap items-center gap-3">
              <p className="text-sm">
                Could not load purchases and invoices. {purchasesError}
              </p>
              <Button variant="outline" onClick={() => void loadPurchases()}>
                Try again
              </Button>
            </div>
          ) : null}
          {purchases !== null ? (
            <Section
              title="Purchases and invoices"
              description="Every plan purchase, with its GST invoice."
            >
              {purchases.length === 0 ? (
                <p className="leading-7">
                  No purchases yet. Your first plan will appear here with its
                  downloadable GST invoice.
                </p>
              ) : (
                <>
                  <div className="hidden md:block">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Date</TableHead>
                          <TableHead>Credits</TableHead>
                          <TableHead>Status</TableHead>
                          <TableHead>Invoice</TableHead>
                          <TableHead className="text-right">Total</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {purchases.map((row) => (
                          <TableRow key={row.id}>
                            <TableCell>{formatDate(row.created_at)}</TableCell>
                            <TableCell>
                              {row.credits_purchased}
                              {row.bonus_credits > 0
                                ? ` + ${row.bonus_credits} bonus`
                                : ""}
                            </TableCell>
                            <TableCell>
                              {PURCHASE_STATUS_LABELS[row.status] ?? row.status}
                            </TableCell>
                            <TableCell>
                              {row.status === "paid" ? (
                                <a
                                  className="inline-flex items-center gap-1 underline"
                                  href={invoiceHref(row.id)}
                                  download
                                >
                                  <Download
                                    className="h-3.5 w-3.5"
                                    aria-hidden="true"
                                  />
                                  {row.invoice_number ?? "Download invoice"}
                                </a>
                              ) : (
                                (row.invoice_number ?? "Not issued")
                              )}
                            </TableCell>
                            <TableCell className="text-right font-medium">
                              {formatInr(row.total_inr)}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                  <ul className="space-y-3 md:hidden">
                    {purchases.map((row) => (
                      <li
                        key={row.id}
                        className="rounded-xl border border-border bg-surface p-4"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <p className="text-sm font-medium">
                              {row.credits_purchased} credits
                              {row.bonus_credits > 0
                                ? ` + ${row.bonus_credits} bonus`
                                : ""}
                            </p>
                            <p className="mt-1 text-xs">
                              {formatDate(row.created_at)},{" "}
                              {PURCHASE_STATUS_LABELS[row.status] ?? row.status}
                            </p>
                          </div>
                          <span className="shrink-0 text-sm font-semibold">
                            {formatInr(row.total_inr)}
                          </span>
                        </div>
                        {row.status === "paid" ? (
                          <a
                            className="mt-2 inline-flex items-center gap-1 text-sm underline"
                            href={invoiceHref(row.id)}
                            download
                          >
                            <Download
                              className="h-3.5 w-3.5"
                              aria-hidden="true"
                            />
                            {row.invoice_number ?? "Download invoice"}
                          </a>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </Section>
          ) : null}

          {data.transactions.length > 0 ? (
            <Section title="Payments" description="What was charged, and when.">
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Date</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Amount</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.transactions.map((row) => (
                      <TableRow key={row.id}>
                        <TableCell>{formatDate(row.created_at)}</TableCell>
                        <TableCell>
                          {row.transaction_type === "credit_pack"
                            ? "Plan purchase"
                            : row.transaction_type === "subscription_charge"
                              ? "Monthly plan"
                            : "Refund"}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              row.status === "success" ? "brand" : "outline"
                            }
                          >
                            {row.status === "success"
                              ? "Paid"
                              : row.status === "failed"
                                ? "Failed"
                                : "Refunded"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right font-medium">
                          {formatInr(row.amount_inr)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </Section>
          ) : null}
        </div>
      ) : null}
    </>
  );
}
