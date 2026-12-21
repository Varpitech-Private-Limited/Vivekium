// What the demo's HR Configuration and Expenses pages start with. Data only:
// `intelligence.ts` reads the store, and the store loads after its seed.
import type { DemoState } from "./types";

const UPDATED = "2026-12-20T06:30:00Z";

export const seedIntelligence = (): DemoState["intelligence"] => ({
  items: [
    { id: "cfg-1", kind: "assessment_charge", summary: "INR 650 for each assessment", effective_from: "2026-04-01", effective_to: null, status: "current", created_by_name: "Asha Sample", created_at: UPDATED },
    { id: "cfg-0", kind: "assessment_charge", summary: "INR 500 for each assessment", effective_from: "2025-04-01", effective_to: "2026-03-31", status: "ended", created_by_name: "Asha Sample", created_at: UPDATED },
  ],
  expenses: [
    { id: "exp-1", kind: "Actual", kind_label: "Actual", category_label: "Job portal", amount_display: "INR 1,20,000", spent_on: "2026-11-04", description: "Three month listing", vendor: null, evidence_reference: "SAMPLE-104", job_title: null, created_by_name: "Asha Sample", voided_at: null, void_reason: null },
  ],
});
