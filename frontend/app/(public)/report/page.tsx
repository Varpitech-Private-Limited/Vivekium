import type { Metadata } from "next";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/report",
  title: "The Report",
  description:
    "It says what a person can do, in words. Every rating is a word. Every remark says what it rests on.",
});

export default function ReportPage() {
  return (
    <main id="main">
      <div className="mx-auto max-w-6xl px-6 py-16 lg:px-10">
        <p className="type-eyebrow text-teal-700">The Report</p>
        <h1 className="mt-4 max-w-3xl type-display">
          The report your leadership will actually read.
        </h1>
        <p className="mt-6 max-w-2xl type-lead">
          It says what a person can do, in words. Every rating is a word. Every remark says what it
          rests on. The probes at the end tell your interviewers where to start.
        </p>

        <Button asChild size="lg" className="mt-10">
          <Link href="/demo">Book Demo</Link>
        </Button>
      </div>
    </main>
  );
}
