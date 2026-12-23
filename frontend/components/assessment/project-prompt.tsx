"use client";

// The optional project prompt, between the consent and the paper, for a
// candidate with no project on their profile. It is a real choice: both
// buttons carry the same weight and neither holds the assessment back.
//
// It comes BEFORE the paper is asked for, because asking for the paper is
// what starts writing its questions, and those draw on the projects.

import * as React from "react";
import Link from "next/link";

import { LegalCard } from "@/components/legal/legal-card";
import { Button } from "@/components/ui/button";
import { apiGet } from "@/lib/api";

export const PROMPT_TITLE = "Strengthen Your Application with Project Details";
export const PROMPT_LINES = [
  "You haven't added any project information to your profile yet.",
  "Sharing your GitHub repositories or project files helps us better understand your practical experience, technical skills and work. This additional context can help us evaluate your application more comprehensively.",
  "You can add your projects now or continue without submitting them.",
];
export const PRIVATE_REPOSITORY_NOTE =
  "If a repository is private, we cannot open its link. Download it as a ZIP file and upload that instead.";
export const COME_BACK_NOTE =
  "If you add projects, come back to this assessment from Applied Jobs. The clock has not started.";

const key = (linkId: string) => `vivekium:project-prompt:${linkId}`;

// shortcut: whether the choice is still open is kept in this browser, so a
// candidate who switches device between consent and this screen is not asked
// again. Keep it on the server if that ever matters.
export function openProjectPrompt(linkId: string): void {
  try {
    window.localStorage.setItem(key(linkId), "open");
  } catch (error) {
    console.warn("the project prompt could not be remembered on this device", error);
  }
}

export function closeProjectPrompt(linkId: string): void {
  try {
    window.localStorage.removeItem(key(linkId));
  } catch (error) {
    console.warn("the project prompt could not be cleared on this device", error);
  }
}

function promptIsOpen(linkId: string): boolean {
  try {
    return window.localStorage.getItem(key(linkId)) === "open";
  } catch (error) {
    console.warn("the project prompt could not be read on this device", error);
    return false;
  }
}

/** Whether to ask: the choice is open and the profile holds no project. A
 *  failed read never stands between the candidate and the assessment. */
export async function projectPromptDue(linkId: string): Promise<boolean> {
  if (!promptIsOpen(linkId)) return false;
  try {
    const { projects } = await apiGet<{ projects: unknown[] }>("/portal/me/projects");
    return projects.length === 0;
  } catch (error) {
    console.warn("the projects could not be read, so the project prompt is skipped", error);
    return false;
  }
}

export function ProjectPrompt({ onContinue }: { onContinue: () => void }) {
  return (
    <LegalCard
      title={PROMPT_TITLE}
      heading="h1"
      className="min-[600px]:max-h-none"
      footer={
        <>
          <Button size="lg" variant="outline" className="px-5 font-semibold" asChild>
            <Link href="/portal/profile#projects">Add Projects</Link>
          </Button>
          <Button size="lg" variant="outline" className="px-5 font-semibold" onClick={onContinue}>
            Continue Without Projects
          </Button>
        </>
      }
    >
      {PROMPT_LINES.map((line) => (
        <p key={line}>{line}</p>
      ))}
      <p>{PRIVATE_REPOSITORY_NOTE}</p>
      <p>{COME_BACK_NOTE}</p>
    </LegalCard>
  );
}
