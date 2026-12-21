// The requisition facts of a job (specification section 2A): what HR states
// when the job is created, and the panel on the job page reads back.

import type { FormFieldSpec, FormValues } from "./schema-form";

export interface RequisitionOptions {
  priorities: string[];
  channels: { value: string; label: string }[];
}

/** The product's own lists, until the server says HR has set others. */
export const STANDARD_OPTIONS: RequisitionOptions = {
  priorities: ["Critical", "High", "Medium", "Low"],
  channels: [
    { value: "careers_board", label: "Vivekium job board" },
    { value: "apply_link", label: "Public application link" },
    { value: "databank", label: "Databank match" },
    { value: "recruiter_sourced", label: "Added by the recruitment team" },
    { value: "agency", label: "Agency" },
    { value: "referral", label: "Employee referral" },
  ],
};

const requisitionFields = ({ priorities, channels }: RequisitionOptions): FormFieldSpec[] => [
  { key: "positions", label: "Number of positions", type: "number", min: 1, whole: true, required: true },
  { key: "priority", label: "Hiring priority", type: "select", required: true, options: priorities.map((value) => ({ value, label: value })) },
  {
    key: "demand_type",
    label: "New position or replacement",
    type: "select",
    required: true,
    options: [
      { value: "new", label: "New position" },
      { value: "replacement", label: "Replacement" },
    ],
  },
  {
    key: "replacement_reference",
    label: "Who or what it replaces",
    type: "text",
    required: true,
    hint: "A name, employee number or earlier job.",
    show_if: { field: "demand_type", equals: "replacement" },
  },
  { key: "business_unit", label: "Business unit", type: "text" },
  { key: "role_family", label: "Role family", type: "text", hint: "For example Engineering, Sales or Finance." },
  { key: "target_joining_date", label: "Target joining date", type: "date" },
  { key: "target_days_to_fill", label: "Target days to fill", type: "number", min: 1, whole: true, hint: "Left empty, the default from HR Configuration applies." },
  {
    key: "planned_channels",
    label: "Planned sourcing channels",
    type: "multi_select",
    options: channels,
  },
  { key: "agency_involved", label: "A recruitment agency is involved", type: "boolean" },
  { key: "agency_fee_terms", label: "Agency fee terms", type: "text", required: true, show_if: { field: "agency_involved", equals: true } },
];

/** Every one of these is optional, so the form keeps them folded away. */
export const REQUISITION_COST_FIELDS: FormFieldSpec[] = [
  { key: "advertising_allocation", label: "Advertising and portal amount", type: "money" },
  { key: "assessment_cost", label: "Assessment cost", type: "money", hint: "Left empty, the central rate applies." },
  { key: "bgv_cost", label: "Background verification cost", type: "money", hint: "Left empty, the central rate applies." },
  { key: "referral_incentive", label: "Referral incentive", type: "money", hint: "Left empty, the central policy applies." },
  { key: "other_expense_amount", label: "Other planned expenses", type: "money" },
  { key: "other_expense_note", label: "What the other expenses are for", type: "text" },
];

export const allRequisitionFields = (options: RequisitionOptions): FormFieldSpec[] => [...requisitionFields(options), ...REQUISITION_COST_FIELDS];

export const newRequisition = (): FormValues => ({
  positions: "1",
  priority: "Medium",
  demand_type: "new",
  replacement_reference: "",
  business_unit: "",
  role_family: "",
  target_joining_date: "",
  target_days_to_fill: "",
  planned_channels: [],
  agency_involved: false,
  agency_fee_terms: "",
  ...Object.fromEntries(REQUISITION_COST_FIELDS.map((field) => [field.key, ""])),
});

export interface PositionSlot {
  id: string;
  number: number;
  status: "open" | "filled" | "cancelled" | "closed";
  reason: string | null;
  changed_at: string | null;
}

export interface RequisitionChange {
  field_label: string;
  from: string | null;
  to: string | null;
  reason: string | null;
  material: boolean;
  changed_by_name: string | null;
  changed_at: string;
}

export interface RequisitionView extends RequisitionOptions {
  /** A fact nobody has stated is null. */
  requisition: Record<string, unknown>;
  slots: PositionSlot[];
  approved_at: string | null;
  changes: RequisitionChange[];
  /** True only for a job approved before Vivekium recorded approvals. */
  can_enter_approval_date: boolean;
  completeness: { completed: number; total: number; missing: string[] };
  currency: string;
  can_edit: boolean;
}
