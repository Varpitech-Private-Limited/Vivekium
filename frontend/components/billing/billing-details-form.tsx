"use client";

import * as React from "react";

import { ApiError, apiGet, apiPut } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";

interface BillingDetails {
  legal_name: string;
  address: string;
  gstin: string;
  state_code: string;
  states: Array<{ code: string; name: string }>;
}

type Draft = Pick<BillingDetails, "legal_name" | "address" | "gstin" | "state_code">;

/**
 * The bill-to block of the GST invoice. The server refuses a GSTIN that is not
 * in the GST format or whose first two digits are not the chosen state, and its
 * sentence is shown as it is.
 */
export function BillingDetailsForm({ canManage }: { canManage: boolean }) {
  const { toast } = useToast();
  const [states, setStates] = React.useState<BillingDetails["states"]>([]);
  const [draft, setDraft] = React.useState<Draft | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  React.useEffect(() => {
    apiGet<BillingDetails>("/billing/details")
      .then(({ states: list, ...rest }) => {
        setStates(list);
        setDraft(rest);
      })
      .catch((e) => setLoadError(e instanceof Error ? e.message : "Could not load billing details."));
  }, []);

  if (loadError) return <p className="text-sm">{loadError}</p>;
  if (!draft) return null;

  const set = (key: keyof Draft) => (value: string) => setDraft({ ...draft, [key]: value });

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!draft) return;
    setBusy(true);
    setError(null);
    try {
      await apiPut("/billing/details", draft);
      toast({ title: "Billing details saved" });
    } catch (e) {
      setError(e instanceof ApiError || e instanceof Error ? e.message : "Could not save billing details.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save} className="grid gap-4 md:grid-cols-2">
      <FormField label="Legal name" htmlFor="bill-legal-name" required>
        <Input id="bill-legal-name" value={draft.legal_name} disabled={!canManage} maxLength={255}
          onChange={(e) => set("legal_name")(e.target.value)} required />
      </FormField>
      <FormField label="GSTIN" htmlFor="bill-gstin">
        <Input id="bill-gstin" value={draft.gstin} disabled={!canManage} maxLength={15} className="uppercase"
          onChange={(e) => set("gstin")(e.target.value)} />
      </FormField>
      <FormField label="Address" htmlFor="bill-address" required className="md:col-span-2">
        <Textarea id="bill-address" value={draft.address} disabled={!canManage} maxLength={500} rows={3}
          onChange={(e) => set("address")(e.target.value)} required />
      </FormField>
      <FormField label="State" htmlFor="bill-state" required>
        <Select value={draft.state_code} onValueChange={set("state_code")} disabled={!canManage}>
          <SelectTrigger id="bill-state">
            <SelectValue placeholder="Select a state" />
          </SelectTrigger>
          <SelectContent>
            {states.map((state) => (
              <SelectItem key={state.code} value={state.code}>
                {state.name} ({state.code})
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </FormField>
      <div className="flex flex-col justify-end gap-2">
        {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
        {canManage ? (
          <Button type="submit" disabled={busy || !draft.state_code} className="w-fit">
            Save billing details
          </Button>
        ) : null}
      </div>
    </form>
  );
}
