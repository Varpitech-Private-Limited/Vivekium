import type { Metadata } from "next";

import { LoginFlow } from "@/components/login-flow";

export const metadata: Metadata = {
  title: "Sign in",
  robots: { index: false, follow: false },
};

// Rendered for each request, because the form depends on the address (the
// destination, the plan, an invitation). A prerendered page could only hold a
// loader until the scripts had run.
export const dynamic = "force-dynamic";

// `/login` on the staff host only: proxy.ts rewrites to this page there, and
// answers its own address with 404 on every host.
export default function StaffLoginPage() {
  return <LoginFlow surface="staff" />;
}
