"use client";

import { ExpensesView } from "@/components/intelligence/expenses";
import { demoExpenses } from "@/lib/demo-sim/intelligence";
import { CompanyPage } from "../../../_components/workspace";

export default function ExpensesPage() {
  return (
    <CompanyPage title="Recruitment expenses" needs={["manage_intelligence_configuration"]} description="Sample spend. Planned, approved, committed and actual amounts are kept apart.">
      <ExpensesView source={demoExpenses} />
    </CompanyPage>
  );
}
