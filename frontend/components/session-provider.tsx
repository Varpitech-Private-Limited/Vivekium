"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import { useSelectedLayoutSegments } from "next/navigation";

const AuthProvider = dynamic(() => import("@/lib/auth-context").then((module) => module.AuthProvider));

/**
 * The session for every page except the demo simulation, which must not ask
 * the API who is signed in or load Firebase (docs/DEMO_COVERAGE.md). The route
 * group is read rather than the URL because the demo host rewrites its paths.
 */
export function SessionProvider({ children }: { children: React.ReactNode }) {
  const demo = useSelectedLayoutSegments()[0] === "(demo)";
  return demo ? <>{children}</> : <AuthProvider>{children}</AuthProvider>;
}
