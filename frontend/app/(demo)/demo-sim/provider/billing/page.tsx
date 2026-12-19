"use client";

import * as React from "react";
import { AlertTriangle, FileText } from "lucide-react";

import { ExportXlsxButton } from "@/components/export-xlsx-button";
import { EmptyState } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { day } from "@/lib/demo-sim/format";
import { customerRecords, type CustomerRecord } from "@/lib/demo-sim/provider";
import { useDemo } from "@/lib/demo-sim/store";
import { inr, type Purchase } from "@/lib/demo-sim/workspace";
import { DataTable } from "../../_components/data-table";
import { DemoPage } from "../../_components/demo-shell";
import { InvoiceDialog } from "../../_components/invoice-dialog";

/** Out of reports, as opposed to never having had any. */
const isOut = (customer: CustomerRecord) => customer.reports <= 0 && Boolean(customer.workspace?.ledger.length);

function Standing({ customer }: { customer: CustomerRecord }) {
  if (isOut(customer)) return <Badge variant="rating5">Out of reports</Badge>;
  return <Badge variant="outline">{customer.reports > 0 ? "Has reports" : "No plan yet"}</Badge>;
}

export default function ProviderBillingPage() {
  const customers = customerRecords(useDemo()).filter((item) => !item.workspace?.archivedAt);
  const [invoice, setInvoice] = React.useState<{ purchase: Purchase; customer: CustomerRecord } | null>(null);
  const stopped = customers.filter(isOut);
  const payments = customers
    .flatMap((customer) => (customer.workspace?.purchases ?? []).map((purchase) => ({ customer, purchase })))
    .sort((a, b) => b.purchase.at.localeCompare(a.purchase.at));

  return (
    <DemoPage
      title="Billing"
      description="Report balances and purchases across the sample customers. Every payment is simulated."
      actions={<ExportXlsxButton fileName="demo-provider-billing" rows={customers.map((item) => ({ customer: item.name, reports: item.reports }))} />}
    >
      <div className="space-y-8">
        {stopped.length ? (
          <div role="status" className="flex items-start gap-3 rounded-xl border border-destructive/50 bg-destructive/5 p-4 text-sm">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <p>
              <span className="block font-semibold">{stopped.length === 1 ? "One customer is out of reports" : `${stopped.length} customers are out of reports`}</span>
              New assessment invitations are paused for {stopped.map((item) => item.name).join(", ")} until they buy a plan or you add reports from the Customers page.
            </p>
          </div>
        ) : null}
        <section className="space-y-3">
          <h2 className="text-subheading font-semibold">Report balances</h2>
          {customers.length === 0 ? (
            <EmptyState title="No active customers" description="Report balances appear here once a customer is onboarded." />
          ) : (
            <DataTable
              label="Report balances"
              columns={["Customer", "Latest plan", "Reports available", "Standing"]}
              rows={customers.map((item) => ({
                key: item.id,
                cells: [item.name, item.workspace?.purchases[0]?.name ?? "None", item.reports, <Standing key="standing" customer={item} />],
              }))}
            />
          )}
        </section>
        <section className="space-y-3">
          <h2 className="text-subheading font-semibold">Purchases</h2>
          {payments.length === 0 ? (
            <EmptyState title="No purchases yet" description="Plans bought in any company workspace appear here." />
          ) : (
            <DataTable
              label="Purchases"
              columns={["Customer", "Plan", "Date", "Total", "Invoice"]}
              rows={payments.map(({ customer, purchase }) => ({
                key: purchase.id,
                cells: [
                  customer.name,
                  `${purchase.name}, ${purchase.reports} reports`,
                  day(purchase.at),
                  inr(purchase.price + purchase.gst),
                  <Button key="invoice" variant="outline" size="sm" aria-label={`View invoice ${purchase.invoice}`} onClick={() => setInvoice({ purchase, customer })}>
                    <FileText aria-hidden="true" /> {purchase.invoice}
                  </Button>,
                ],
              }))}
            />
          )}
        </section>
      </div>
      {invoice ? <InvoiceDialog purchase={invoice.purchase} customer={invoice.customer.name} address={invoice.customer.location} onClose={() => setInvoice(null)} /> : null}
    </DemoPage>
  );
}
