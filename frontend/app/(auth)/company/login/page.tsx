import type { Metadata } from "next";

import { LoginFlow } from "@/components/login-flow";

export const metadata: Metadata = {
  title: "Client login",
  robots: { index: false },
};

// Rendered for each request, because the form depends on the address (the
// destination, the plan, an invitation). A prerendered page could only hold a
// loader until the scripts had run.
export const dynamic = "force-dynamic";

// Every company role (the Company Super Admin, managers, recruiters, hiring
// and interview managers, and the leadership roles) signs in HERE, with an
// email, a password and a security check. There is no Google button: the
// server refuses a Google sign-in for a company account even when a caller
// skips this page (auth spec 2.6 and 7.2). Team members arrive through their
// invitation first; nobody creates a company account from this page.
export default function CompanyLoginPage() {
  return <LoginFlow surface="company" />;
}
