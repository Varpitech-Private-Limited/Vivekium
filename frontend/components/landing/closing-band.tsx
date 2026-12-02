import Link from "next/link";

import { Button } from "@/components/ui/button";

export function ClosingBand() {
  return (
    <section
      className="bg-navy-900 px-6 py-20 text-center text-white lg:px-10 lg:py-24"
    >
      <div
        className="mx-auto flex max-w-3xl flex-col items-center"
      >
        <h2 className="type-section-title text-white">
          Run one role. Read the reports.
        </h2>
        <p className="mt-5 type-lead text-white/80">
          Thirty minutes. A job you are already hiring for. You leave knowing if
          this belongs in your stack.
        </p>
        <div className="mt-8">
          <Button
            asChild
            size="lg"
            variant="outline"
            className="border-white bg-white text-black hover:border-white hover:bg-white/90 hover:text-black"
          >
            <Link href="/demo">Book Demo</Link>
          </Button>
        </div>
      </div>
    </section>
  );
}
