"use client";

import { ExportXlsxButton } from "@/components/export-xlsx-button";
import { customers } from "@/lib/demo-sim/bd";
import { useDemo } from "@/lib/demo-sim/store";
import { CustomerList } from "../../_components/customer-list";
import { DemoPage } from "../../_components/demo-shell";

export default function CustomersPage() {
  const rows = customers(useDemo()).map((lead) => ({
    id: lead.id,
    name: lead.company_name,
    industry: lead.industry ?? "Not set",
    location: lead.location ?? "Not set",
    contact: lead.contact_name ?? "No contact name",
    email: lead.contact_email ?? "No email",
    signedAt: lead.agreement_at,
  }));
  return (
    <DemoPage
      title="Customers"
      description="Every company whose agreement was signed, with their primary contact."
      actions={<ExportXlsxButton fileName="demo-customers" rows={rows.map(({ name, industry, location, contact, email }) => ({ company: name, industry, location, contact, email }))} />}
    >
      <CustomerList rows={rows} />
    </DemoPage>
  );
}
