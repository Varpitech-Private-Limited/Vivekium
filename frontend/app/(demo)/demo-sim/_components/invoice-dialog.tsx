import { DetailItem } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { day } from "@/lib/demo-sim/format";
import { GST_PERCENT } from "@/lib/demo-sim/seed-workspace";
import { inr, type Purchase } from "@/lib/demo-sim/workspace";

export function InvoiceDialog({ purchase, customer, address, onClose }: { purchase: Purchase; customer: string; address: string; onClose: () => void }) {
  const lines: [string, number][] = [
    [`${purchase.name} plan, ${purchase.reports} reports`, purchase.price],
    [`GST at ${GST_PERCENT} percent`, purchase.gst],
  ];
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Sample invoice {purchase.invoice}</DialogTitle>
          <DialogDescription>Made for this demo. It is not a tax invoice and nothing was charged.</DialogDescription>
        </DialogHeader>
        <dl className="grid gap-4 sm:grid-cols-2">
          <DetailItem label="Billed to">{customer}{address ? `, ${address}` : ""}</DetailItem>
          <DetailItem label="Date">{day(purchase.at)}</DetailItem>
        </dl>
        <dl className="divide-y divide-border border-y border-border text-sm">
          {lines.map(([label, amount]) => (
            <div key={label} className="flex justify-between gap-4 py-3">
              <dt>{label}</dt>
              <dd className="tabular-nums">{inr(amount)}</dd>
            </div>
          ))}
          <div className="flex justify-between gap-4 py-3 font-semibold">
            <dt>Total</dt>
            <dd className="tabular-nums">{inr(purchase.price + purchase.gst)}</dd>
          </div>
        </dl>
        <DialogFooter><Button variant="outline" onClick={onClose}>Close invoice</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
