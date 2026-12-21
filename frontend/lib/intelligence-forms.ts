// The write half of the Intelligence layer: Central HR Configuration, expenses
// and a job's requisition facts. Types and field lists only, no network.

import type { FormFieldSpec } from "./schema-form";

export interface ConfigurationItem {
  id: string;
  kind: string;
  summary: string;
  effective_from: string;
  effective_to: string | null;
  status: "current" | "scheduled" | "ended";
  created_by_name: string | null;
  created_at: string;
}

export interface ConfigurationKind {
  kind: string;
  label: string;
  description: string;
  fields: FormFieldSpec[];
  /** The amount covers one stretch of time, so its end is needed too. */
  period_required: boolean;
  items: ConfigurationItem[];
  missing: boolean;
  missing_reason: string | null;
  /** The measures that need it, by name. None: the item is optional. */
  unlocks: string[];
}

export interface Configuration {
  kinds: ConfigurationKind[];
}

export interface Expense {
  id: string;
  kind: string;
  kind_label: string;
  category_label: string;
  amount_display: string;
  spent_on: string;
  description: string | null;
  vendor: string | null;
  evidence_reference: string | null;
  job_title: string | null;
  created_by_name: string | null;
  voided_at: string | null;
  void_reason: string | null;
}

export interface Expenses {
  fields: FormFieldSpec[];
  items: Expense[];
}

/** Where the two pages read and write: the API, or the demo's own memory. */
export interface ConfigurationSource {
  read: () => Promise<Configuration>;
  add: (kind: string, values: Record<string, unknown>, from: string, to: string | null) => Promise<unknown>;
  end: (id: string, on: string) => Promise<unknown>;
}

export interface ExpenseSource {
  read: () => Promise<Expenses>;
  add: (values: Record<string, unknown>) => Promise<unknown>;
  void: (id: string, reason: string) => Promise<unknown>;
}
