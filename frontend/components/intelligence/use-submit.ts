"use client";

import * as React from "react";

import { useToast } from "@/components/ui/toast";

const words = (error: unknown) => (error instanceof Error ? error.message : "Try again in a moment.");

/** One submission at a time: a second click before React re-renders is ignored too. */
export function useSubmit() {
  const { toast } = useToast();
  const running = React.useRef(false);
  const [busy, setBusy] = React.useState(false);
  const submit = async (failure: string, work: () => Promise<void>): Promise<void> => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      await work();
    } catch (error) {
      toast({ title: failure, description: words(error), variant: "destructive" });
    } finally {
      running.current = false;
      setBusy(false);
    }
  };
  return { busy, submit };
}

/** Reads once, again on `reload`, and keeps what is on screen while it does. */
export function useLoaded<T>(read: () => Promise<T>) {
  const [data, setData] = React.useState<T | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [attempt, setAttempt] = React.useState(0);
  React.useEffect(() => {
    let active = true;
    setError(null);
    read()
      .then((result) => active && setData(result))
      .catch((reason: unknown) => active && setError(words(reason)));
    return () => {
      active = false;
    };
  }, [read, attempt]);
  const reload = React.useCallback(() => setAttempt((count) => count + 1), []);
  return { data, error, reload, setData };
}
