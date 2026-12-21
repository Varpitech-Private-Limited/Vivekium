"use client";

import { ExpensesView } from "@/components/intelligence/expenses";
import { ManageIntelligencePage } from "@/components/intelligence/manage-page";
import { expenseSource } from "@/lib/intelligence-api";

export default function ExpensesPage() {
  return (
    <ManageIntelligencePage title="Recruitment expenses" description="Planned, approved, committed and actual spend are kept apart. A salary budget is not a recruitment expense.">
      <ExpensesView source={expenseSource} />
    </ManageIntelligencePage>
  );
}
