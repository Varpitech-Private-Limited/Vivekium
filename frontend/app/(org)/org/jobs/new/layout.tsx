import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "Create a job" };

export default function NewJobLayout({ children }: { children: React.ReactNode }) {
  return children;
}
