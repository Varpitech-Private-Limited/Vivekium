import type { Metadata } from "next";

import { DemoFlow } from "@/components/landing/demo-flow";
import { publicPageMetadata } from "@/lib/site";

import { DemoForm } from "./demo-form";

export const metadata: Metadata = publicPageMetadata({
  path: "/demo",
  title: "Book Demo",
  description:
    "Bring a job you are already hiring for. We show you how that job becomes a Vivekium Report.",
});

export default function DemoPage() {
  return (
    <main id="main">
      <section className="mx-auto max-w-6xl px-6 py-16 lg:px-10 lg:py-24">
        <div className="grid items-center gap-12 min-[900px]:grid-cols-[1.1fr_.9fr] min-[900px]:gap-16">
          <div>
            <p className="type-eyebrow text-teal-700">Book Demo</p>
            <h1 className="mt-4 type-display">Thirty minutes. One role.</h1>
            <p className="mt-6 type-lead">
              Bring a job you are already hiring for. We show you how that job becomes a Vivekium Report, using your role and not a made-up tour.
            </p>
            <DemoForm />
          </div>
          <div className="min-[900px]:order-last">
            <DemoFlow />
          </div>
        </div>
      </section>
    </main>
  );
}
