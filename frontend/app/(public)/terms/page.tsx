import type { Metadata } from "next";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/terms",
  title: "Terms",
  description:
    "Terms governing access to and use of Vivekium.",
});

const TERMS = [
  ["Using Vivekium", "You may use Vivekium only through an authorised account and for lawful candidate and people operations. Keep account credentials secure, provide accurate information and promptly remove access for people who no longer need it."],
  ["Customer responsibility", "Customers decide which roles to publish, which candidates to progress and what messages to send. AI output is decision support and must be reviewed by an authorised team member. Customers are responsible for having a lawful basis and giving required notices for data they upload or ask Vivekium to process."],
  ["Candidate responsibility", "Candidates must submit information they reasonably believe is accurate and must not impersonate another person. Assessment and validation responses should be their own unless the workflow expressly permits assistance."],
  ["Assessments", "When you take an assessment, your camera and microphone record the session, audio and video. Spoken answers are converted to text and only the text is kept. Copying and pasting are blocked and each attempt is recorded. Your answers, the recording and the reports prepared from them are shared with the employer that invited you, for that job only. That employer may view and download your reports for that job and may not use them for another job or purpose without your consent; you can withdraw download consent from your candidate page. The reports and the recording are removed when the employer closes the job. Starting an assessment means you agree to these terms and to the Privacy Policy."],
  ["Plans and payment", "Vivekium plans are charged in Indian rupees at the displayed plan price plus GST. There is no setup fee, annual commitment or lock-in. The customer may cancel at any time; cancellation stops future renewals at the end of the paid period. Reports are shared across all open jobs. Each plan includes a fixed number of reports. Reports you have not used roll over for three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once for each new customer."],
  ["Acceptable use", "Do not attempt to bypass access controls, scrape private workspaces, reverse engineer security measures, upload malware, interfere with service availability, use the service for unlawful discrimination or submit information you are not entitled to share."],
  ["Intellectual property", "Vivekium, the Tatva Assessment, the V-HINT Analysis, product design, software and platform content belong to Vivekium or its licensors. Customers and candidates retain rights in the information they submit and grant the limited permission needed to operate the requested service."],
  ["Availability and changes", "We work to provide a low-latency, reliable service but cannot promise uninterrupted availability. We may change features to improve safety, reliability or legal compliance. Material changes affecting purchased reports or personal-data handling will be communicated through reasonable channels."],
  ["Suspension and termination", "We may suspend access to protect users, investigate misuse, comply with law or address unpaid charges. Data export and deletion on termination follow the applicable agreement, privacy notice and legal retention duties."],
  ["Liability", "To the extent permitted by law, Vivekium is not responsible for a customer’s final candidate decision, indirect losses or information supplied by another user. Nothing in these terms limits a right or liability that cannot lawfully be limited."],
  ["Governing law", "These terms are governed by the laws of India. Courts with jurisdiction in Hyderabad, Telangana will have jurisdiction, subject to any mandatory dispute-resolution rights that apply."],
] as const;

export default function TermsPage() {
  return (
    <main id="main" className="mx-auto max-w-4xl px-6 py-20 lg:px-10 lg:py-28">
      <p className="type-eyebrow text-brand-600">Terms of use</p>
      <h1 className="mt-4 type-section-title">Clear responsibilities make the platform work</h1>
      <p className="mt-5 type-lead">
        These terms govern access to Vivekium. A signed customer agreement or order form may add commercial terms; if it conflicts with this page, the signed document controls for that customer.
      </p>
      <p className="mt-3 text-sm">Effective: 21 December 2026</p>
      <div className="mt-12 space-y-10">
        {TERMS.map(([title, body], index) => (
          <section key={title}>
            <h2 className="text-xl font-semibold">{index + 1}. {title}</h2>
            <p className="mt-3 text-pretty leading-8">{body}</p>
          </section>
        ))}
        <section>
          <h2 className="text-xl font-semibold">11. Contact</h2>
          <p className="mt-3 leading-8">
            Questions about these terms may be sent to{" "}
            <a className="font-semibold text-brand-600 underline underline-offset-4" href="mailto:contact@vivekium.com">
              contact@vivekium.com
            </a>.
          </p>
        </section>
      </div>
    </main>
  );
}
