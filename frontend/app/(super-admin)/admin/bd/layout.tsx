import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "Business Development" };

export default function AdminBDLayout({ children }: { children: React.ReactNode }) {
  return children;
}
