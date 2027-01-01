import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "HR Configuration" };

export default function IntelligenceConfigurationLayout({ children }: { children: React.ReactNode }) {
  return children;
}
