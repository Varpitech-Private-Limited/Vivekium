"use client";

// The one thing the demo adds to the product's pages: a strip that says the
// data is invented, who you are viewing as, and how to switch or start again.
// It takes its own room at the bottom of the window (`--demo-bar` in
// globals.css) and lies under dialogs and menus, so it covers none of them.
import * as React from "react";
import Link from "next/link";
import { Mail, RotateCcw, Users } from "lucide-react";

import { resetDemo, useDemo } from "@/lib/demo-sim/store";
import { signedIn, signOut } from "@/lib/demo-backend/session";

export function DemoBar() {
  const state = useDemo();
  const who = signedIn();
  const persona = state.personas.find((item) => item.id === who?.personaId);
  const link =
    "inline-flex h-9 shrink-0 items-center gap-1.5 rounded-md px-2 font-medium underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-current";
  return (
    <div
      role="note"
      data-demo-bar
      className="fixed inset-x-0 bottom-0 z-[45] flex h-[var(--demo-bar)] items-center justify-center gap-0.5 bg-navy-600 px-2 text-xs text-white dark:bg-white dark:text-black"
    >
      <span className="truncate px-2">
        Demo with sample data{persona ? `: ${persona.name}, ${persona.role}` : ""}
      </span>
      <Link className={link} href="/" onClick={() => signOut()}>
        <Users className="h-3.5 w-3.5" aria-hidden="true" /> Switch person
      </Link>
      <Link className={link} href="/demo-sim/emails">
        <Mail className="h-3.5 w-3.5" aria-hidden="true" /> Emails
      </Link>
      <button
        type="button"
        className={link}
        onClick={() => {
          if (!window.confirm("Start the demo again? Everything you changed goes back to the sample data.")) return;
          resetDemo();
          signOut();
          window.location.assign("/");
        }}
      >
        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" /> Reset
      </button>
    </div>
  );
}
