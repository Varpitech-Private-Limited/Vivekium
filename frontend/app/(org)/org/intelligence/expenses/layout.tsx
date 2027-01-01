import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "Recruitment expenses" };

export default function IntelligenceExpensesLayout({ children }: { children: React.ReactNode }) {
  return children;
}
