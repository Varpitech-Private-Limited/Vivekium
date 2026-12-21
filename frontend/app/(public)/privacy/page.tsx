import type { Metadata } from "next";
import Link from "next/link";
import { LegalSections } from "@/components/legal/legal-sections";
import { PRIVACY_POLICY } from "@/lib/legal/documents";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/privacy",
  title: "Privacy",
  description:
    "How Vivekium handles candidate, customer and visitor information.",
});

export default function PrivacyPage() {
  return (
    <main id="main" className="mx-auto max-w-4xl px-6 py-20 lg:px-10 lg:py-28">
      <h1 className="type-section-title">{PRIVACY_POLICY.heading}</h1>
      <p className="mt-5 type-lead">{PRIVACY_POLICY.lead}</p>
      <p className="mt-3 text-sm">{PRIVACY_POLICY.effective}</p>
      <div className="mt-12 space-y-10">
        <LegalSections document={PRIVACY_POLICY} />
      </div>
      <p className="mt-12 border-t border-border pt-6 text-sm">
        Also read our <Link className="font-semibold text-brand-600 underline" href="/terms">Terms of Use</Link>.
      </p>
    </main>
  );
}
