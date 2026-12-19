"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { newCustomerErrors, onboardCustomer, wordCount, type NewCustomer } from "@/lib/demo-sim/provider";
import { ChoiceField } from "../_components/record-editor";
import { useRun } from "../_components/workspace";

const INDUSTRIES = ["Technology", "Finance", "Healthcare", "Retail", "Manufacturing", "Education", "Other"];

/** Long enough for the real form's hundred words, so a visitor need not write them. */
const SAMPLE_CULTURE =
  "This sample company works in small teams that own a problem from the first question to the finished result. " +
  "Every Monday each team writes a short plan that anyone in the company can read, and every second Friday they show what they finished. " +
  "Decisions are made by the person closest to the work, after asking the people it affects, and the reasons are written down so nobody has to guess later. " +
  "New people are paired with a colleague for their first month and are encouraged to question how things are done. " +
  "Managers meet each person once a week and talk about growth as often as delivery. " +
  "Hours are flexible around a shared core of the day, and time off is taken, not saved.";

export function OnboardDialog({ onClose }: { onClose: () => void }) {
  const { busy, run } = useRun();
  const [values, setValues] = React.useState<NewCustomer>({ name: "", email: "", industry: "", culture: "", about: "" });
  const [checked, setChecked] = React.useState(false);
  const problems = newCustomerErrors(values);
  const errors = checked ? problems : {};

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (Object.keys(problems).length) return;
    const done = { title: "Customer onboarded", description: "The owner's invitation is under Every email, from the demo's front page." };
    if (await run((draft) => onboardCustomer(draft, values), done)) onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Onboard a customer</DialogTitle>
          <DialogDescription>Creates the workspace and invites its Company Owner.</DialogDescription>
        </DialogHeader>
        <form onSubmit={save} noValidate className="space-y-4">
          <FormField label="Company name" htmlFor="new-name" required error={errors.name}>
            <Input id="new-name" value={values.name} onChange={(event) => setValues({ ...values, name: event.target.value })} />
          </FormField>
          <FormField label="Company Owner's email" htmlFor="new-email" required error={errors.email} hint="For example owner@newcompany.example">
            <Input id="new-email" type="email" value={values.email} onChange={(event) => setValues({ ...values, email: event.target.value })} />
          </FormField>
          <FormField label="Industry" htmlFor="new-industry" required error={errors.industry}>
            <ChoiceField id="new-industry" value={values.industry} options={INDUSTRIES} onChange={(industry) => setValues({ ...values, industry })} />
          </FormField>
          <FormField label="Company culture" htmlFor="new-culture" required error={errors.culture} hint={`${wordCount(values.culture)} words, 100 to 500 required`}>
            <Textarea id="new-culture" rows={6} value={values.culture} onChange={(event) => setValues({ ...values, culture: event.target.value })} />
          </FormField>
          <Button type="button" variant="outline" size="sm" onClick={() => setValues({ ...values, culture: SAMPLE_CULTURE })}>Demo: fill in a sample culture</Button>
          <FormField label="About the company" htmlFor="new-about">
            <Textarea id="new-about" rows={3} value={values.about} onChange={(event) => setValues({ ...values, about: event.target.value })} />
          </FormField>
          <DialogFooter className="gap-2">
            <Button type="button" variant="outline" disabled={busy} onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={busy}>{busy ? "Creating" : "Create customer"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
