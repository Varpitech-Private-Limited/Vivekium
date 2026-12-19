"use client";

import * as React from "react";

import { useToast } from "@/components/ui/toast";
import { act } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";

/** Do one thing at a time, say it is done, or show the sentence it was refused with. */
export function useAction() {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const run = async (key: string, done: string, recipe: (draft: DemoState) => void): Promise<boolean> => {
    setBusy(key);
    setError(null);
    try {
      await act(recipe);
      toast({ title: done });
      return true;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "That did not work. Please try again.");
      return false;
    } finally {
      setBusy(null);
    }
  };
  return { busy, error, run };
}

export const SELECT =
  "flex h-10 w-full rounded-lg border border-input bg-surface px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60";

/** The end of a chosen day, where this person is. */
export const endOfDay = (date: string) => new Date(`${date}T23:59:59`).toISOString();

export const toLines = (text: string) => text.split("\n").map((line) => line.trim()).filter(Boolean);
