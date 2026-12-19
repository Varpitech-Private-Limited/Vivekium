"use client";

import * as React from "react";
import { Archive, ArchiveRestore, Plus } from "lucide-react";

import { ExportXlsxButton } from "@/components/export-xlsx-button";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { customerRecords, setArchived } from "@/lib/demo-sim/provider";
import { useDemo } from "@/lib/demo-sim/store";
import { CustomerList } from "../_components/customer-list";
import { DemoPage } from "../_components/demo-shell";
import { useRun } from "../_components/workspace";
import { CustomerDialog } from "./customer-dialog";
import { OnboardDialog } from "./onboard-dialog";

/** Every workspace: the companies with jobs in the demo and the ones BD has signed. */
export default function ProviderCustomersPage() {
  const all = customerRecords(useDemo());
  const { busy, run } = useRun();
  const [archived, setShowArchived] = React.useState(false);
  const [openId, setOpenId] = React.useState<string | null>(null);
  const [adding, setAdding] = React.useState(false);
  const shown = all.filter((item) => Boolean(item.workspace?.archivedAt) === archived);
  const open = all.find((item) => item.id === openId);

  return (
    <DemoPage
      title="Customers"
      description="Every customer workspace on the platform. An agreement signed in Business Development appears here."
      actions={
        <>
          <ExportXlsxButton
            fileName="demo-provider-customers"
            rows={shown.map((item) => ({ customer: item.name, industry: item.industry, contact: item.contact, team: item.team.length, jobs: item.jobs.length, candidates: item.candidates, reports: item.reports }))}
          />
          <Button onClick={() => setAdding(true)}><Plus aria-hidden="true" /> Onboard customer</Button>
        </>
      }
    >
      <div className="mb-5 flex items-center gap-3">
        <Switch id="show-archived" checked={archived} onCheckedChange={setShowArchived} />
        <Label htmlFor="show-archived">Show archived customers</Label>
      </div>
      <CustomerList
        rows={shown}
        empty={archived ? { title: "No archived customers", description: "Archived customers appear here. Nothing is deleted when a customer is archived." } : undefined}
        action={(row) => (
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" aria-label={`Open ${row.name}`} onClick={() => setOpenId(row.id)}>Open</Button>
            <Button
              variant="outline"
              size="sm"
              disabled={busy}
              aria-label={`${archived ? "Restore" : "Archive"} ${row.name}`}
              onClick={() =>
                void run((draft) => setArchived(draft, row.id, !archived), {
                  title: archived ? "Customer restored" : "Customer archived",
                  description: archived ? `${row.name} is active again.` : `${row.name} is hidden from the active list. Nothing was deleted.`,
                })
              }
            >
              {archived ? <ArchiveRestore aria-hidden="true" /> : <Archive aria-hidden="true" />} {archived ? "Restore" : "Archive"}
            </Button>
          </div>
        )}
      />
      {open ? <CustomerDialog key={open.id} customer={open} onClose={() => setOpenId(null)} /> : null}
      {adding ? <OnboardDialog onClose={() => setAdding(false)} /> : null}
    </DemoPage>
  );
}
