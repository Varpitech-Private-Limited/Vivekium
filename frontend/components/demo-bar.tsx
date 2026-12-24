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
    "inline-flex h-10 min-w-10 shrink-0 items-center justify-center gap-1.5 rounded-md px-2 font-medium underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-current";
  // On a phone the links are their icons, so the person and the role fit whole.
  const label = "sr-only md:not-sr-only";
  return (
    <div
      role="note"
      data-demo-bar
      className="fixed inset-x-0 bottom-0 z-[45] flex h-[var(--demo-bar)] items-center justify-center gap-0.5 bg-violet-600 px-2 text-xs text-white dark:bg-white dark:text-black"
    >
      <p className="min-w-0 flex-1 px-1 leading-4 md:flex-none md:px-2">
        <span className="md:hidden">Demo data</span>
        <span className="hidden md:inline">Demo with sample data</span>
        {persona ? (
          <>
            <span>: {persona.name}</span>
            <span className="hidden md:inline">, </span>
            <span className="block md:inline">{persona.role}</span>
          </>
        ) : null}
      </p>
      <Link className={link} href="/" onClick={() => signOut()}>
        <Users className="h-4 w-4 md:h-3.5 md:w-3.5" aria-hidden="true" /> <span className={label}>Switch person</span>
      </Link>
      {/* Its own tab, as a mailbox is: a page that waits for a code from an email keeps its place. */}
      <Link className={link} href="/demo-sim/emails" target="_blank">
        <Mail className="h-4 w-4 md:h-3.5 md:w-3.5" aria-hidden="true" /> <span className={label}>Emails</span>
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
        <RotateCcw className="h-4 w-4 md:h-3.5 md:w-3.5" aria-hidden="true" /> <span className={label}>Reset</span>
      </button>
    </div>
  );
}
