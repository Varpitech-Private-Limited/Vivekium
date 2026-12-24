import type { Metadata } from "next";
import Link from "next/link";
import { LegalContents, LegalSections } from "@/components/legal/legal-sections";
import { PRIVACY_POLICY } from "@/lib/legal/documents";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/privacy",
  title: "Privacy & Refund Policy",
  description:
    "How Varpitech handles personal data when you visit Vivekium, use its services or interact with us.",
});

export default function PrivacyPage() {
  return (
    <main id="main" className="mx-auto max-w-2xl px-6 py-20 lg:px-10 lg:py-28">
      <h1 className="type-section-title">{PRIVACY_POLICY.heading}</h1>
      <p className="mt-5 type-lead">{PRIVACY_POLICY.lead}</p>
      <p className="mt-3 text-sm">{PRIVACY_POLICY.effective}</p>
      <p className="mt-1 text-sm">Legal · Varpitech Private Limited</p>
      <p className="mt-8 text-pretty leading-8">{PRIVACY_POLICY.preamble}</p>
      <LegalContents document={PRIVACY_POLICY} />
      <div className="mt-12 space-y-10">
        <LegalSections document={PRIVACY_POLICY} />
      </div>
      <p className="mt-12 border-t border-border pt-6 text-sm">
        Also read our <Link className="font-semibold text-violet-600 underline" href="/terms">Terms & Conditions</Link>.
      </p>
    </main>
  );
}
