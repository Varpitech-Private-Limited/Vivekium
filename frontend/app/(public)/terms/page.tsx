import type { Metadata } from "next";
import { LegalContents, LegalSections } from "@/components/legal/legal-sections";
import { TERMS_OF_SERVICE } from "@/lib/legal/documents";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/terms",
  title: "Terms",
  description:
    "Terms governing access to and use of Vivekium and related Varpitech services.",
});

export default function TermsPage() {
  return (
    <main id="main" className="mx-auto max-w-2xl px-6 py-20 lg:px-10 lg:py-28">
      <h1 className="type-section-title">{TERMS_OF_SERVICE.heading}</h1>
      <p className="mt-5 type-lead">{TERMS_OF_SERVICE.lead}</p>
      <p className="mt-3 text-sm">{TERMS_OF_SERVICE.effective}</p>
      <p className="mt-1 text-sm">Legal · Varpitech Private Limited</p>
      <p className="mt-8 text-pretty leading-8">{TERMS_OF_SERVICE.preamble}</p>
      <LegalContents document={TERMS_OF_SERVICE} />
      <div className="mt-12 space-y-10">
        <LegalSections document={TERMS_OF_SERVICE} />
      </div>
    </main>
  );
}
