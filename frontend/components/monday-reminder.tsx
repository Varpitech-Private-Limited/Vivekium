"use client";

// The Monday records reminder (owner change document of 2026-12-29, B3).
// The same sentence for every company. It informs; it deletes nothing.

import * as React from "react";
import { X } from "lucide-react";
import { usePathname } from "next/navigation";

import { useAuth } from "@/lib/auth-context";
import { mondayInIndia } from "@/lib/monday-reminder";
import { Button } from "@/components/ui/button";

export const MONDAY_REMINDER =
  "Please delete all physical and soft copies of the assessment records of candidates who were not selected or did not join, as per their consent. The “Delete by” date is shown against each candidate.";

export function MondayReminder() {
  const userId = useAuth().user?.id ?? "";
  // Read again on each page, so a tab left open into Monday still shows it.
  const pathname = usePathname();
  const [key, setKey] = React.useState<string | null>(null);

  React.useEffect(() => {
    const monday = mondayInIndia(new Date());
    const next = monday ? `vivekium-monday-reminder:${userId}:${monday}` : null;
    setKey(next && window.localStorage.getItem(next) !== "closed" ? next : null);
  }, [userId, pathname]);

  if (!key) return null;
  return (
    <div role="note" className="mb-5 flex items-start gap-3 rounded-xl border border-border bg-secondary p-4">
      <p className="flex-1 text-sm font-medium">{MONDAY_REMINDER}</p>
      <Button
        variant="ghost"
        size="icon"
        className="-my-1.5 shrink-0"
        aria-label="Close the reminder"
        onClick={() => {
          window.localStorage.setItem(key, "closed");
          setKey(null);
        }}
      >
        <X className="h-4 w-4" aria-hidden />
      </Button>
    </div>
  );
}
