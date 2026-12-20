"use client";

import * as React from "react";
import { AlertTriangle, CalendarClock, FileText } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { DetailItem, EmptyState, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FIRST_TIME_PURCHASE } from "@/lib/plan-terms";
import { day } from "@/lib/demo-sim/format";
import { PLANS, gstOn } from "@/lib/demo-sim/seed-workspace";
import { update } from "@/lib/demo-sim/store";
import { alreadyBought, balance, buyPlan, expireReports, inr, passMonth, titleOf, workspaceFor, type Ledger, type Purchase } from "@/lib/demo-sim/workspace";
import { DataTable } from "../../_components/data-table";
import { InvoiceDialog } from "../../_components/invoice-dialog";
import { CompanyPage, useRun, useWorkspace } from "../../_components/workspace";

const EVENT: Record<Ledger["event"], string> = {
  added: "Reports added",
  used: "Assessment completed",
  adjusted: "Adjustment by Vivekium",
  expired: "Reports expired",
};
const PAGE = 10;
/** At or below this many reports the page says they are running low. */
const LOW = 20;

const count = (rows: Ledger[]) => Math.abs(rows.reduce((sum, row) => sum + row.delta, 0));

export default function CompanyBillingPage() {
  const { me, company, workspace, can } = useWorkspace();
  const { busy, run } = useRun();
  const [shown, setShown] = React.useState(PAGE);
  const [invoice, setInvoice] = React.useState<Purchase | null>(null);

  // Time passes between visits, so what lapsed since is written to the statement before it is read.
  const companyId = me?.companyId;
  const lapsed = workspace?.lots.some((lot) => lot.left > 0 && lot.expiresAt <= new Date().toISOString());
  React.useEffect(() => {
    if (companyId && lapsed) update((draft) => expireReports(workspaceFor(draft, companyId)));
  }, [companyId, lapsed]);
  if (!me || !company) return null;

  const canBuy = can("manage_billing");
  const left = balance(workspace);
  const ledger = workspace?.ledger ?? [];
  const now = new Date().toISOString();
  const thisMonth = now.slice(0, 7);
  const lots = (workspace?.lots ?? [])
    .filter((lot) => lot.left > 0 && lot.expiresAt > now)
    .sort((a, b) => a.expiresAt.localeCompare(b.expiresAt));
  const used = ledger.filter((row) => row.event === "used");

  return (
    <CompanyPage title="Billing" needs={["view_billing"]} description="Your report balance, what used it, and your purchases. Payments here are simulated and nothing is charged.">
      <div className="space-y-6">
        <ReadOnlyNotice canEdit={canBuy} resource="billing" message={`You are ${titleOf(me)}. You can read billing but not buy a plan.`} />
        {left <= LOW ? (
          <div role="alert" className="flex items-start gap-3 rounded-xl border border-destructive/50 bg-destructive/5 p-4 text-sm">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <p>
              <span className="block font-semibold">{left <= 0 ? "You have no reports left" : "Reports running low"}</span>
              {left <= 0
                ? "New invitations and assessments are paused until you buy a plan below."
                : `Reports left: ${left}. Buy a plan below to keep inviting candidates.`}
            </p>
          </div>
        ) : null}

        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Section title="Report balance" description="One balance, shared across all your open jobs.">
            <p className="text-sm">
              <span className="block text-4xl font-semibold tabular-nums">{left}</span>
              {left === 1 ? "report" : "reports"} available
            </p>
            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              <DetailItem label="Used this month">{count(used.filter((row) => row.at.startsWith(thisMonth)))}</DetailItem>
              <DetailItem label="Carried over from earlier months">
                {lots.filter((lot) => !lot.at.startsWith(thisMonth)).reduce((sum, lot) => sum + lot.left, 0)}
              </DetailItem>
              <DetailItem label="Used to date">{count(used)}</DetailItem>
              <DetailItem label="Expired to date">{count(ledger.filter((row) => row.event === "expired"))}</DetailItem>
            </dl>
          </Section>
          <Section
            title="Rollover"
            description="Unused reports roll over for three months from purchase. The ones that expire first are used first."
            actions={
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={() => void run((draft) => passMonth(draft, me.companyId), { title: "One month has passed", description: "Any reports older than three months have expired." })}
              >
                <CalendarClock aria-hidden="true" /> Demo: let a month pass
              </Button>
            }
          >
            {lots.length === 0 ? <p className="text-sm">Nothing is waiting to expire.</p> : null}
            <ul className="divide-y divide-border">
              {lots.map((lot) => (
                <li key={lot.id} className="flex flex-wrap justify-between gap-x-4 gap-y-1 py-3 text-sm">
                  <span><span className="block font-semibold">{lot.name}</span>From {day(lot.at)}</span>
                  <span className="sm:text-right"><span className="block font-semibold">{lot.left} left</span>Use by {day(lot.expiresAt)}</span>
                </li>
              ))}
            </ul>
          </Section>
        </div>

        <Section title="Buy reports" description="One report covers a V-HINT Analysis and its background verification section. Buy again at any time.">
          <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {PLANS.map((plan) => {
              const bought = alreadyBought(workspace, plan.id);
              const total = inr(plan.price + gstOn(plan.price));
              return (
                <li key={plan.id} className="flex flex-col rounded-lg border border-border p-4 text-sm">
                  <span className="flex flex-wrap items-center justify-between gap-2 text-subheading font-semibold">
                    {plan.name}
                    {plan.oneTime ? <Badge variant="outline">{FIRST_TIME_PURCHASE}</Badge> : null}
                  </span>
                  <span className="mt-2">{plan.reports} reports</span>
                  <span className="mt-2 text-heading font-semibold tabular-nums">{inr(plan.price)}</span>
                  <span className="mb-4 flex-1">GST {inr(gstOn(plan.price))}. Total {total}.</span>
                  <ConfirmButton
                    variant="outline"
                    disabled={!canBuy || busy || bought}
                    destructive={false}
                    title={`Buy the ${plan.name} plan?`}
                    description={`This is a simulated purchase of ${plan.reports} reports for ${total} including GST. Nothing is charged and no payment details are asked for.`}
                    confirmLabel="Simulate purchase"
                    onConfirm={() =>
                      void run((draft) => buyPlan(draft, me.id, plan.id), { title: "Reports added", description: `${plan.reports} reports are in your balance. Nothing was charged.` })
                    }
                  >
                    {bought ? "Already bought" : `Buy ${plan.name}`}
                  </ConfirmButton>
                </li>
              );
            })}
          </ul>
        </Section>

        <section className="space-y-3">
          <h2 className="text-subheading font-semibold">Usage statement</h2>
          {ledger.length === 0 ? (
            <EmptyState title="No report movements yet" description="Reports you buy and use are listed here, newest first." />
          ) : (
            <DataTable
              label="Usage statement"
              columns={["What happened", "Date", "Reports"]}
              rows={ledger.slice(0, shown).map((row) => ({
                key: row.id,
                cells: [row.note ? `${EVENT[row.event]}: ${row.note}` : EVENT[row.event], day(row.at), `${row.delta > 0 ? "+" : ""}${row.delta}`],
              }))}
            />
          )}
          {ledger.length > shown ? <Button variant="outline" onClick={() => setShown(shown + PAGE)}>Show older movements</Button> : null}
        </section>

        <section className="space-y-3">
          <h2 className="text-subheading font-semibold">Purchases and invoices</h2>
          {workspace?.purchases.length ? (
            <DataTable
              label="Purchases and invoices"
              columns={["Plan", "Date", "Reports", "Total", "Status", "Invoice"]}
              rows={workspace.purchases.map((row) => ({
                key: row.id,
                cells: [
                  row.name,
                  day(row.at),
                  row.reports,
                  inr(row.price + row.gst),
                  "Paid (simulated)",
                  <Button key="invoice" variant="outline" size="sm" aria-label={`View invoice ${row.invoice}`} onClick={() => setInvoice(row)}>
                    <FileText aria-hidden="true" /> {row.invoice}
                  </Button>,
                ],
              }))}
            />
          ) : (
            <EmptyState title="No purchases yet" description="Your first plan will appear here with its sample invoice." />
          )}
        </section>
      </div>
      {invoice ? <InvoiceDialog purchase={invoice} customer={company.name} address={company.location} onClose={() => setInvoice(null)} /> : null}
    </CompanyPage>
  );
}
