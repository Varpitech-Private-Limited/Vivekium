"use client";

/**
 * The most this job may pay above its budget (build document 2026-12-27,
 * section 10). The Candidates list's Compensation column reads it: above the
 * budget and within this limit is "Marginally matching", above it "Not
 * matching". Company-only money: never shown to a candidate or sent to a
 * model. Saved on its own, because it is not part of the locked job.
 */

import * as React from "react";

import { apiGet, apiPut } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";

interface Settings {
  pay_max_inr: number | null;
  pay_limit_inr: number | null;
  can_edit: boolean;
}

export function PayLimitField({ jobId }: { jobId: string }) {
  const { toast } = useToast();
  const id = React.useId();
  const url = `/api/v2/vhint/jobs/${jobId}/settings`;
  const [settings, setSettings] = React.useState<Settings | null>(null);
  const [value, setValue] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  React.useEffect(() => {
    let live = true;
    apiGet<Settings>(url)
      .then((got) => {
        if (!live) return;
        setSettings(got);
        setValue(got.pay_limit_inr == null ? "" : String(got.pay_limit_inr));
      })
      .catch(() => live && setSettings(null));
    return () => {
      live = false;
    };
  }, [url]);

  // Only the people who may see the job's pay see its limit.
  if (!settings?.can_edit) return null;

  const save = async () => {
    setBusy(true);
    try {
      const saved = await apiPut<Settings>(url, { pay_limit_inr: value.trim() === "" ? null : Number(value) });
      setSettings(saved);
      toast({ title: "Pay limit saved" });
    } catch (e) {
      toast({ title: "The pay limit was not saved", description: e instanceof Error ? e.message : undefined, variant: "destructive" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="flex min-w-0 flex-col gap-1.5">
        <Label htmlFor={id}>Pay limit above the budget (INR)</Label>
        <Input
          id={id}
          type="number"
          min={settings.pay_max_inr ?? 0}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          className="w-56"
        />
      </div>
      <Button variant="outline" disabled={busy} onClick={() => void save()}>
        Save limit
      </Button>
      <p className="basis-full text-xs">
        Expected pay above the budget and within this limit reads Marginally matching on the
        Candidates list. Only your company sees it.
      </p>
    </div>
  );
}
