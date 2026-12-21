// The one source of the Terms of Service and the Privacy Policy. The public
// pages (/terms, /privacy) and the card the portals open both render it, so the
// wording a person agrees to is the wording that is published.

export interface LegalDocument {
  /** What the consent sentence and the card call the document. */
  name: string;
  /** The full page on the public site. */
  path: string;
  heading: string;
  lead: string;
  effective: string;
  sections: readonly (readonly [title: string, body: string])[];
  /** Section titles carry their number. */
  numbered: boolean;
  /** The last section, whose sentence has the contact address in the middle. */
  contact: { title: string; before: string; after: string };
}

export const TERMS_OF_SERVICE: LegalDocument = {
  name: "Terms of Service",
  path: "/terms",
  heading: "Clear responsibilities make the platform work",
  lead: "These terms govern access to Vivekium. A signed customer agreement or order form may add commercial terms; if it conflicts with this page, the signed document controls for that customer.",
  effective: "Effective: 21 December 2026",
  numbered: true,
  sections: [
    ["Using Vivekium", "You may use Vivekium only through an authorised account and for lawful candidate and people operations. Keep account credentials secure, provide accurate information and promptly remove access for people who no longer need it."],
    ["Customer responsibility", "Customers decide which roles to publish, which candidates to progress and what messages to send. AI output is decision support and must be reviewed by an authorised team member. Customers are responsible for having a lawful basis and giving required notices for data they upload or ask Vivekium to process."],
    ["Candidate responsibility", "Candidates must submit information they reasonably believe is accurate and must not impersonate another person. Assessment and validation responses should be their own unless the workflow expressly permits assistance."],
    ["Assessments", "When you take an assessment, your camera and microphone record the session, audio and video. Spoken answers are converted to text and only the text is kept. Copying and pasting are blocked and each attempt is recorded. Your answers, the recording and the reports prepared from them are shared with the employer that invited you, for that job only. That employer may view and download your reports for that job and may not use them for another job or purpose without your consent; you can withdraw download consent from your candidate page. The reports and the recording are removed when the employer closes the job. Starting an assessment means you agree to these terms and to the Privacy Policy."],
    ["Plans and payment", "Vivekium plans are charged in Indian rupees at the displayed plan price plus GST. There is no setup fee, annual commitment or lock-in. The customer may cancel at any time; cancellation stops future renewals at the end of the paid period. Reports are shared across all open jobs. Reports you have not used roll over for a maximum of three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once per company and is valid for 30 days."],
    ["Acceptable use", "Do not attempt to bypass access controls, scrape private workspaces, reverse engineer security measures, upload malware, interfere with service availability, use the service for unlawful discrimination or submit information you are not entitled to share."],
    ["Intellectual property", "Vivekium, its AI assessment, the V-HINT Analysis, product design, software and platform content belong to Vivekium or its licensors. Customers and candidates retain rights in the information they submit and grant the limited permission needed to operate the requested service."],
    ["Availability and changes", "We work to provide a low-latency, reliable service but cannot promise uninterrupted availability. We may change features to improve safety, reliability or legal compliance. Material changes affecting purchased reports or personal-data handling will be communicated through reasonable channels."],
    ["Suspension and termination", "We may suspend access to protect users, investigate misuse, comply with law or address unpaid charges. Data export and deletion on termination follow the applicable agreement, privacy notice and legal retention duties."],
    ["Liability", "To the extent permitted by law, Vivekium is not responsible for a customer’s final candidate decision, indirect losses or information supplied by another user. Nothing in these terms limits a right or liability that cannot lawfully be limited."],
    ["Governing law", "These terms are governed by the laws of India. Courts with jurisdiction in Hyderabad, Telangana will have jurisdiction, subject to any mandatory dispute-resolution rights that apply."],
  ],
  contact: {
    title: "11. Contact",
    before: "Questions about these terms may be sent to ",
    after: ".",
  },
};

export const PRIVACY_POLICY: LegalDocument = {
  name: "Privacy Policy",
  path: "/privacy",
  heading: "Your information should never be a mystery",
  lead: "This notice explains how Vivekium handles digital personal data. It is designed to support the Digital Personal Data Protection Act, 2023 and the Digital Personal Data Protection Rules, 2025 as their provisions become applicable.",
  effective: "Effective: 14 December 2026",
  numbered: false,
  sections: [
    ["What we collect", "Account identifiers, profile and resume information, role applications, assessment responses, validation records, communications, customer workspace activity, billing records and security/audit events. We collect only what the relevant workflow requires."],
    ["Why we process it", "To provide the service, match profiles to roles, administer assessments, prepare V-HINT Analyses, support customer decisions, send requested workflow messages, prevent misuse, meet legal obligations and improve reliability. We do not use a protected characteristic to make a candidate decision."],
    ["Email we send", "We send service email only: sign-in codes, invitations to apply or to take an assessment, application and assessment updates, report notices, and verification requests to previous employers. An employer using Vivekium may invite you at the address in a resume they hold. We do not send marketing email or buy address lists. We stop sending to an address that permanently bounces or reports our email as spam. To stop receiving email from Vivekium, write to contact@vivekium.com."],
    ["Consent and notices", "Where processing relies on consent, the interface states the purpose before collection. Separate controls cover background or previous-employer verification and retention in the Vivekium Databank for future role matching. Withdrawing Databank consent stops future reuse; it does not erase records that must be retained for a live application or legal obligation."],
    ["AI and human decisions", "AI assists with extraction, matching, drafting and structured analysis. It does not make the final customer decision. Customers remain responsible for reviewing evidence and deciding whether to progress a candidate. Vivekium records key actions for later review."],
    ["Sharing", "Candidate information is shared with the customer workspace connected to the role and with service providers that help us operate hosting, authentication, storage, communication, payment and AI services under appropriate contractual and security controls. We do not sell personal data."],
    ["Retention and deletion", "We retain information only for the stated purpose, a customer’s documented retention setting, a legal requirement or the period needed to resolve a dispute. When no lawful purpose remains, information is deleted or irreversibly de-identified. Where applicable, advance notice is provided before account-linked data is erased for inactivity."],
    ["Security and incidents", "Controls include tenant isolation, role and capability checks, encryption in transit, protected session cookies, append-only audit records and restricted provider credentials. If a personal-data breach occurs, Vivekium follows the notification and remediation duties that apply at that time."],
    ["Your choices and rights", "Subject to applicable law, you may request access to a summary of your personal data and processing, correction or completion, erasure, consent withdrawal, grievance handling and nomination. We may need to verify identity before acting on a request."],
  ],
  contact: {
    title: "Contact and grievance handling",
    before: "Write to ",
    after: " with the subject “Privacy request”. We aim to acknowledge a grievance within 7 days and provide a substantive response within 30 days. If you are not satisfied, you may use the remedies available under applicable law.",
  },
};
