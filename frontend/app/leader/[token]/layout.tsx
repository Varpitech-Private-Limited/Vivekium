import type { Metadata } from "next";

/** NOINDEX: the path carries one leader's private token. */
export const metadata: Metadata = {
  title: "Your input on a role",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default function LeaderInputLayout({ children }: { children: React.ReactNode }) {
  return children;
}
