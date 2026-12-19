"use client";

import { customers } from "@/lib/demo-sim/bd";
import { useDemo } from "@/lib/demo-sim/store";
import { CustomerList, type CustomerRow } from "../_components/customer-list";
import { DemoPage } from "../_components/demo-shell";

/** Every workspace: the companies with jobs in the demo and the ones BD has signed. */
export default function ProviderCustomersPage() {
  const state = useDemo();
  const rows: CustomerRow[] = [
    ...customers(state).map((lead) => ({
      id: lead.id,
      name: lead.company_name,
      industry: lead.industry ?? "Not set",
      location: lead.location ?? "Not set",
      contact: lead.contact_name ?? "No contact name",
      email: lead.contact_email ?? "No email",
      signedAt: lead.agreement_at,
    })),
    ...state.companies.map((company) => {
      const owner = state.personas.find((p) => p.organisation === company.name && p.role === "Company Owner");
      return { ...company, contact: owner?.name ?? "Hiring team", email: owner?.email ?? "No email", signedAt: null };
    }),
  ];
  return (
    <DemoPage title="Customers" description="Every customer workspace on the platform. An agreement signed in Business Development appears here.">
      <CustomerList rows={rows} />
    </DemoPage>
  );
}
