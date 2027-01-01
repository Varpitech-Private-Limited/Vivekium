"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import { useSelectedLayoutSegments } from "next/navigation";

import { installDemoFetch, preloadDemoBackend } from "@/lib/demo-backend/install";
import { installDemoLinks } from "@/lib/demo-backend/links";
import { isDemoRuntime } from "@/lib/demo-backend/runtime";

const AuthProvider = dynamic(() => import("@/lib/auth-context").then((module) => module.AuthProvider));
const DemoBar = dynamic(() => import("@/components/demo-bar").then((module) => module.DemoBar));

/**
 * The session for every page. On the demo host the product's API calls are
 * answered in this browser (lib/demo-backend), installed here, before any page
 * below asks for anything. The demo's own hub and mailbox (route group
 * `(demo)`) need no session.
 */
export function SessionProvider({ children }: { children: React.ReactNode }) {
  installDemoFetch();
  installDemoLinks();
  const hub = useSelectedLayoutSegments()[0] === "(demo)";
  if (!hub) preloadDemoBackend();
  const [demo, setDemo] = React.useState(false);
  React.useEffect(() => {
    setDemo(isDemoRuntime());
  }, []);
  if (hub) return <>{children}</>;
  return (
    <AuthProvider>
      {children}
      {demo ? <DemoBar /> : null}
    </AuthProvider>
  );
}
