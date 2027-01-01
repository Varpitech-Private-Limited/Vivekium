import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "Compliance and legal documents" };

export default function ComplianceLayout({ children }: { children: React.ReactNode }) {
  return children;
}
