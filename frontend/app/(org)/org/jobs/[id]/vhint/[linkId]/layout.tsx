import type { Metadata } from "next";

// The page is a Client Component, which cannot name its own browser tab.
export const metadata: Metadata = { title: "Candidate V-HINT Analysis" };

export default function CandidateVHintLayout({ children }: { children: React.ReactNode }) {
  return children;
}
