import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: { default: "Job", template: "%s | Vivekium" } };

export default function JobLayout({ children }: { children: React.ReactNode }) {
  return children;
}
