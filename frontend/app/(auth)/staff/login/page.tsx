import { Suspense } from "react";
import type { Metadata } from "next";

import { BrandLoader } from "@/components/brand";
import { LoginFlow } from "@/components/login-flow";

export const metadata: Metadata = {
  title: "Sign in",
  robots: { index: false, follow: false },
};

// `/login` on the staff host only: proxy.ts rewrites to this page there, and
// answers its own address with 404 on every host.
export default function StaffLoginPage() {
  return (
    <Suspense fallback={<BrandLoader className="min-h-screen" />}>
      <LoginFlow surface="staff" />
    </Suspense>
  );
}
