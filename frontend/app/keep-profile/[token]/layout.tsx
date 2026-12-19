import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "Keep my profile", robots: { index: false, follow: false } };

export default function KeepProfileLayout({ children }: { children: React.ReactNode }) {
  return children;
}
