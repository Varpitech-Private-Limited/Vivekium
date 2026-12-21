"use client";

import * as React from "react";

import { useDemo } from "@/lib/demo-sim/store";
import type { Candidate, DemoState } from "@/lib/demo-sim/types";

const CandidateContext = React.createContext<Candidate | null>(null);
export const CandidateProvider = CandidateContext.Provider;

/** The signed-in candidate and the demo data. Only used under the candidate layout. */
export function useCandidate(): { candidate: Candidate; state: DemoState } {
  const candidate = React.useContext(CandidateContext);
  const state = useDemo();
  if (!candidate) throw new Error("useCandidate needs the candidate layout");
  return { candidate, state };
}

/** A file the browser makes itself, such as a copy of the candidate's data. */
export function downloadText(fileName: string, content: string | Blob): void {
  const url = URL.createObjectURL(content instanceof Blob ? content : new Blob([content], { type: "text/plain" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}
