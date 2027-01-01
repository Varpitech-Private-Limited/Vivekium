import type { Metadata } from "next";

import { LoginPageFlow } from "@/components/login-flow";

// A sign-in form is not content. `index: false` keeps it out of results;
// `follow` is left alone so the links out of the page still carry weight.
export const metadata: Metadata = {
  title: "Login",
  robots: { index: false },
};

// Rendered for each request, because the form depends on the address (the
// destination, the plan, an invitation). A prerendered page could only hold a
// loader until the scripts had run.
export const dynamic = "force-dynamic";

// The CANDIDATE sign-in page (Google or email and password). Company team
// members sign in at /company/login.
export default function LoginPage() {
  return <LoginPageFlow />;
}
