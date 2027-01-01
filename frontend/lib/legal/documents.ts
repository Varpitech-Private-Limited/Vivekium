// The one source of the Terms and the Privacy Policy, in the owner's wording
// (2026-12-21). The public pages (/terms, /privacy) and the card the portals
// open both render it, so the wording a person agrees to is the wording that is
// published. A change here moves ASSESSMENT_TERMS_VERSION or
// ASSESSMENT_PRIVACY_POLICY_VERSION (backend/app/core/config.py) with it.

export interface LegalDocument {
  /** What the consent sentence and the card call the document. */
  name: string;
  /** The full page on the public site. */
  path: string;
  heading: string;
  lead: string;
  effective: string;
  preamble: string;
  /** A section's title, then its paragraphs; an inner list is a bulleted list. */
  sections: readonly (readonly [title: string, body: readonly (string | readonly string[])[]])[];
}

export const TERMS_OF_SERVICE: LegalDocument = {
  name: "Terms of Service",
  path: "/terms",
  heading: "Terms & Conditions",
  lead: "Terms governing access to and use of Vivekium and related Varpitech services.",
  effective: "Effective date: 1 January 2027",
  preamble: "These Terms and Conditions (\"Terms\") govern your access to and use of www.vivekium.com, Vivekium applications and related services (collectively, the \"Platform\") operated by VARPITECH PRIVATE LIMITED (\"Varpitech\", \"we\", \"us\" or \"our\"). By accessing or using the Platform, you agree to these Terms and our Privacy Policy. If you do not agree, do not use the Platform.",
  sections: [
    ["1. About Varpitech and the Platform", [
      "Varpitech Private Limited is an Indian private limited company engaged in software development, IT and computer consultancy, technology services, software products and HR-related technology advisory and solutions. Vivekium is a Varpitech product that applies AI to support the understanding and analysis of Human Intelligence in an organisational context. The Platform may include product information, subscription plans, demonstrations, client access, candidate access, reports and related services. Specific features may vary by plan, configuration or separate written agreement.",
    ]],
    ["2. Eligibility and authority", [
      "You must be at least 18 years old and legally competent to contract under applicable Indian law to use the Platform. If you access the Platform for a company or other organisation, you represent that you are authorised to accept these Terms on its behalf. Candidate users must provide accurate information and use the Platform only for the purposes communicated to them.",
    ]],
    ["3. Accounts, access and security", [
      "Certain features require an account. You must provide accurate, complete and current information and keep your login credentials confidential. You are responsible for activity conducted through your account and must notify us promptly at contact@vivekium.com if you suspect unauthorised access or misuse. We may suspend or restrict access where reasonably necessary to protect the Platform, users or data, investigate suspected misuse, comply with law or address a breach of these Terms.",
    ]],
    ["4. Client organisation responsibilities", [
      "A client organisation and its authorised users are responsible for:",
      [
        "providing accurate and lawful job, role, organisation and other information;",
        "ensuring they have the authority and lawful basis to submit personal data relating to candidates or other individuals, and providing required notices and obtaining required consents or authorisations;",
        "using candidate information, reports, verification information and AI-generated outputs only for legitimate, disclosed and lawful purposes;",
        "restricting access to authorised personnel and maintaining appropriate confidentiality;",
        "reviewing reports and outputs in context and making independent, fair and legally compliant employment decisions; and",
        "complying with applicable employment, privacy, anti-discrimination, data-protection and other laws.",
      ],
      "Assessment records downloaded by the client. This covers the records created through the Platform: the V-HINT report, interview transcript, background verification records and any other assessment record that the Platform may create. The client organisation may download them only to make the hiring decision for that job.",
      "If the candidate becomes an employee, the client organisation may keep these records as part of its employee records. If the candidate does not become an employee, for any reason, it may keep them only for the period the candidate has chosen. If the candidate has not agreed to any period, it must delete them once the hiring decision for that job is complete. A longer period applies only where a law requires it.",
      "Resumes uploaded by the client organisation are its own records, and it is responsible for them.",
      "If the client organisation keeps, shares or uses these records in any other way, it is solely responsible and liable under the Digital Personal Data Protection Act, 2023 and other applicable laws, and will bear any claim, penalty, loss or cost that results. To the extent the law allows, Varpitech is not liable for records kept outside the Platform by the client organisation.",
    ]],
    ["5. Candidate responsibilities", [
      "Candidates must provide information that is accurate and not misleading, must not submit information belonging to another person without authority, and must not upload unlawful, infringing or malicious material. Candidates should review any notices presented when submitting information or participating in a Platform activity. Questions about the hiring process or an employer's use of candidate information may also be directed to the relevant client organisation.",
    ]],
    ["6. Assessments", [
      "Each assessment is one interview with Vivekium AI. The candidate answers each question by speaking or typing. If the candidate speaks, the candidate's browser changes the voice into text, on their computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text. Candidates must take the interview personally, answer truthfully and follow the rules shown before it begins. One time limit covers the whole interview and is measured by our server. It does not run while the next question is being prepared. An answer cannot be changed once it is sent.",
      "Audio consent. By agreeing to these Terms, the candidate consents to the use of their voice as follows. If you speak, your browser changes your voice into text. Depending on your device, this happens on your computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text. Your answers are used only for this job and only by this employer. No video is recorded.",
      "The candidate must stay in fullscreen and must not copy, paste, leave fullscreen or open other tabs or windows. Copying, cutting, pasting, dragging text and keyboard shortcuts are blocked where the browser allows it. Leaving fullscreen, switching tabs or windows and each attempt to copy or paste are recorded. Abuse, and attempts to manipulate the AI, are recorded and lower the candidate's result. The interview is not ended for any of these.",
      "We collect the candidate's answers, Join and Stay details, timings and browser activity such as leaving fullscreen, switching tabs and attempts to copy or paste. AI analyses the answers to prepare a V-HINT Analysis that is used to assess the candidate for that job. It can contain errors and supports a human decision, as section 8 describes. The client organisation's hiring team for that job may view and download the candidate's report and interview transcript.",
      "Once given, consent to an assessment cannot be withdrawn from the assessment screen or the candidate's account. To withdraw it, the candidate writes to Vivekium support at contact@vivekium.com. Withdrawal does not undo processing already done. Assessment data is kept and deleted as described in section 7 of the Privacy Policy.",
      "If the connection is lost, the answer is saved every few seconds and the time stops while the candidate is away. After 90 seconds without a sign from the candidate's screen, the absence is treated as a break. The candidate returns through the same link with a new one-time code sent by email, and the question that was interrupted is replaced with a similar one. A candidate may return twice within 24 hours. After that, or after 24 hours away, the assessment ends, no V-HINT Analysis is prepared and no credit is used.",
      "An assessment is complete when the candidate answers its last question or its time has run out. If a candidate does not open an assessment, no V-HINT Analysis is prepared from it. If an assessment ends before it is completed, for any reason, it is treated as unfinished and uses no credit from the client organisation's plan. Information already given in an unfinished assessment is kept and deleted in the same way as other assessment data for that job.",
    ]],
    ["7. Permitted use and restrictions", [
      "Subject to these Terms and any applicable subscription or written agreement, we grant you a limited, non-exclusive, non-transferable and revocable right to access and use the Platform for its intended personal or internal business purpose. You must not:",
      [
        "use the Platform unlawfully or in violation of another person's rights;",
        "copy, reproduce, modify, distribute, sell, sublicense or create derivative works from the Platform or its content except as expressly permitted;",
        "scrape, crawl, harvest or use automated means to extract data without our prior written permission;",
        "attempt unauthorised access to accounts, systems, servers or data, or interfere with Platform security or operation;",
        "upload malware, malicious code or material that is unlawful, defamatory, abusive or infringing;",
        "impersonate another person, misrepresent your affiliation or misuse another user's credentials;",
        "reverse engineer, decompile or attempt to discover source code, models, prompts, security controls or non-public technical components except to the extent such restriction is prohibited by law; or",
        "use Platform outputs or data to build, train or improve a competing service, or disclose confidential product information, except with our written permission or as permitted by law.",
      ],
    ]],
    ["8. AI-generated outputs and decision-making", [
      "Vivekium uses Applied AI and related technologies to analyse information supplied to the Platform and generate structured outputs, reports and insights, including V-HINT Analysis and additional indicators where available. Outputs depend on the accuracy, completeness and context of the information provided and may contain errors, omissions or limitations. AI-generated outputs are intended to support human review and decision-making; they are not guarantees, certifications or definitive predictions of an individual's future performance, joining, tenure or suitability.",
      "Varpitech does not make an employment decision on behalf of a client organisation. The client organisation is responsible for reviewing outputs, applying appropriate human judgement, validating material information and ensuring that decisions are lawful, fair and non-discriminatory. No candidate should be rejected or selected solely on an unreviewed automated output where applicable law requires meaningful human involvement or other safeguards.",
    ]],
    ["9. Background verification and third-party services", [
      "Where background verification or other external validation is offered, it is subject to the relevant feature, service scope, authorisation and applicable law. Verification may depend on information supplied by the individual, client or external sources. Varpitech does not warrant that third-party records or responses will be complete, current or error-free. Third-party providers may have their own terms and privacy notices.",
      "Background verification covers the previous employers a candidate names. After the candidate has submitted their employment history and been shortlisted, a request goes to the HR contact the candidate gave for each employer, asking about details such as the employment period, job title and pay. The candidate is asked for consent to this contact in the candidate portal. A candidate with no previous employer has no such verification.",
      "The outcome depends on whether each employer replies and on what its records show. A verification is not described as confirmed until it is. Until then, its status shows, for example, that it has not started, that a response is awaited or that the contact could not be reached.",
    ]],
    ["10. Subscriptions, orders, pricing and payment", [
      "Plans, features, usage limits, validity periods and prices are described on the Plans & Pricing page or in an applicable order or written proposal. Prices are displayed in Indian Rupees, and applicable taxes will be stated at checkout or in the relevant invoice. An order is accepted when Varpitech confirms it or provisions the relevant service. Payments may be processed through third-party payment gateways; their terms apply to payment processing. We are not responsible for a transaction failure caused by a bank or payment gateway, but we will reasonably assist with payment-related enquiries.",
      "Unless expressly stated otherwise in the applicable plan or written agreement, subscriptions and unused entitlements are governed by the validity, usage, rollover and other conditions displayed when the order is placed. You are responsible for reviewing those conditions before purchase.",
      "Credits are used only when a candidate's V-HINT report for one job is ready and visible to the client organisation: 1, 2 or 4 credits, by the level of the job. No credit is used when the assessment is sent, completed, not completed or abandoned, or when the report fails.",
    ]],
    ["11. Cancellation and refunds", [
      "Cancellation and refund requests are governed by the Cancellation and Refund Policy set out in the Privacy & Refund Policy page, which forms part of these Terms. In general, a cancellation request should be made promptly and may not be available after service activation, provisioning, commencement or delivery. A refund request may be submitted within 7 days of payment and is subject to the deductions and conditions described in that Policy. Statutory rights that cannot be excluded remain unaffected.",
    ]],
    ["12. Intellectual property", [
      "The Platform and its software, design, text, graphics, logos, reports, documentation, methods, product names and other materials are owned by or licensed to Varpitech and are protected by applicable intellectual-property laws. These Terms do not transfer ownership to you. You may use Platform outputs made available to you for your legitimate internal business purpose, subject to third-party rights, confidentiality obligations, your subscription and applicable law. All trademarks and logos remain the property of their respective owners. The materials protected by this section include Vivekium, V-HINT, and the structure and methods of the V-HINT Analysis.",
    ]],
    ["13. User content and information", [
      "You retain ownership of information and materials you submit (\"User Content\"). You grant Varpitech a limited, non-exclusive licence to host, process, reproduce and use User Content only as reasonably necessary to operate, secure, provide and improve the services, comply with law and perform the relevant agreement. You represent that you have all rights, notices, consents and authority necessary to submit the User Content and permit this processing. We may remove or restrict content that is unlawful, infringing, harmful or in breach of these Terms.",
    ]],
    ["14. Confidentiality", [
      "Each party must protect non-public business, technical, personal and product information received from the other party and use it only for the purpose for which it was disclosed. This obligation does not apply to information that is public through no breach, already lawfully known, independently developed or required to be disclosed by law. Client organisations and users must treat candidate information and reports as confidential and restrict access to those with a legitimate need to know.",
    ]],
    ["15. Third-party links and services", [
      "The Platform may link to or integrate third-party websites, tools or services. Such services are not controlled by Varpitech and may be subject to separate terms and privacy policies. We do not endorse or assume responsibility for their content, availability or practices.",
    ]],
    ["16. Availability, changes and support", [
      "We aim to maintain the Platform but do not guarantee uninterrupted or error-free availability. Maintenance, upgrades, third-party dependencies, network conditions or events beyond our reasonable control may affect access. We may update, modify or discontinue features, provided that any applicable contractual commitments and legal requirements are respected. Support channels and service levels, if any, will be those stated in the relevant plan or written agreement.",
    ]],
    ["17. Disclaimer of warranties", [
      "To the maximum extent permitted by law, the Platform and its content are provided on an \"as is\" and \"as available\" basis. We disclaim warranties, express or implied, including warranties of accuracy, completeness, merchantability, fitness for a particular purpose and non-infringement. We do not warrant that the Platform will be uninterrupted, error-free or free from harmful components. Nothing in this clause excludes a warranty or right that cannot lawfully be excluded.",
    ]],
    ["18. Limitation of liability", [
      "To the maximum extent permitted by applicable law, Varpitech, its directors, employees, affiliates and licensors will not be liable for indirect, incidental, special, consequential or punitive loss, or loss of profits, business, goodwill or data arising from use of or inability to use the Platform. To the maximum extent permitted by law, Varpitech's aggregate liability for a claim relating to a paid service will not exceed the amount paid by the relevant user or client to Varpitech for that service during the 12 months preceding the event giving rise to the claim. Nothing in these Terms excludes or limits liability that cannot be excluded or limited under applicable law.",
    ]],
    ["19. Indemnity", [
      "You agree to indemnify Varpitech and its directors, employees and affiliates against third-party claims, losses and reasonable costs arising from your unlawful use of the Platform, your breach of these Terms, your infringement of another person's rights or User Content submitted by you, except to the extent caused by Varpitech's breach of law or these Terms.",
    ]],
    ["20. Suspension and termination", [
      "We may suspend or terminate access where reasonably necessary due to a material breach, security risk, unlawful activity, non-payment, legal requirement or threat to the Platform or its users. Where practicable, we will provide notice and an opportunity to address the issue. You may stop using the Platform and request account closure by contacting us, subject to outstanding obligations, lawful retention requirements and applicable subscription terms. Provisions that by their nature should survive termination will continue to apply.",
      "When a client organisation's account is closed, its users can no longer sign in, its open jobs are closed, and the assessment data for those jobs is deleted as described in section 7 of the Privacy Policy. Files stored for the account are scheduled for deletion 30 days after it is closed. Invoices and payment records are kept. Other records stay in our database and are not shown to other client organisations.",
      "A candidate can delete their own profile in the candidate portal at any time. Section 7 of the Privacy Policy states what is deleted and what is kept.",
    ]],
    ["21. Changes to these Terms", [
      "We may revise these Terms by publishing an updated version on this page with a new effective date. Where required by law, we will provide additional notice or obtain consent. Continued use after the revised Terms take effect constitutes acceptance to the extent permitted by law.",
    ]],
    ["22. Governing law and jurisdiction", [
      "These Terms are governed by the laws of India. Subject to applicable law, disputes arising out of or in connection with these Terms or the Platform shall be brought before the courts of competent jurisdiction at Hyderabad, Telangana. The High Court for the State of Telangana, with its principal seat at Hyderabad, shall exercise such jurisdiction as is conferred on it by the Constitution of India and applicable law.",
    ]],
    ["23. Contact details", [
      "VARPITECH PRIVATE LIMITED",
      "Survey No. 64, Building No. 9, 13th Floor, Madhapur, Shaikpet, Hyderabad, Telangana, India – 500081.",
      "Email: contact@vivekium.com",
      "Telephone: +91 8121 999 603.",
    ]],
  ],
};

export const PRIVACY_POLICY: LegalDocument = {
  name: "Privacy Policy",
  path: "/privacy",
  heading: "Privacy Policy",
  lead: "How Varpitech handles personal data when you visit Vivekium, use its services or interact with us.",
  effective: "Effective date: 1 January 2027",
  preamble: "This Privacy Policy explains how VARPITECH PRIVATE LIMITED (\"Varpitech\", \"we\", \"us\" or \"our\") collects, uses, shares and protects personal data through www.vivekium.com, Vivekium applications and related services (collectively, the \"Platform\"). By using the Platform, you acknowledge this Policy. Where consent is required by applicable law, we will seek it in the manner required by law.",
  sections: [
    ["1. Personal data we may collect", [
      "Depending on how you use the Platform, we may collect:",
      [
        "Account and contact information: name, business email address, telephone number, login and account details, designation and communication preferences.",
        "Organisation information: organisation name, business contact details, subscription and account-administration information, and information provided by authorised client users.",
        "Job and role information: job descriptions, role expectations, skills, responsibilities and other information submitted by a client in connection with a hiring requirement.",
        "Candidate information: profile details, CV/resume, education, employment history, skills, experience, responses, documents and other information submitted by or on behalf of a candidate or client.",
        "Assessment and interaction information: responses, work-related examples, assessment inputs, interview or interaction records and related outputs where those features are used and appropriately notified. For an assessment this includes the questions asked, the answers, Join and Stay details, timings and browser activity such as leaving fullscreen, switching tabs and attempts to copy or paste. If the candidate speaks, the candidate's browser changes the voice into text, on their computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text. No video is recorded.",
        "Verification information: information and documents supplied or authorised for background verification, and verification results received from relevant sources or service providers.",
        "Transaction and support information: plan selections, invoices, payment status (not necessarily full payment-card details), enquiries, feedback and support communications.",
        "Technical and usage information: device, browser, log, IP address, cookie, access and Platform usage information collected through ordinary technical operation and similar technologies.",
      ],
      "We do not knowingly seek personal data from children under 18 for the Platform's services. If you believe a child has provided personal data without legally required authorisation, contact us so that we can review the matter.",
    ]],
    ["2. How we receive personal data", [
      "We may receive information directly from you; from a client organisation or its authorised users in connection with a hiring or business requirement; from candidates who submit their information; from verification or technology service providers; and automatically through the Platform, cookies and similar technologies. A client that submits another person's information is responsible for having the authority and lawful basis to do so and for providing any notices required by law.",
    ]],
    ["3. Purposes for which we use personal data", [
      "We use personal data, as applicable, to:",
      [
        "create and administer accounts and provide access to the Platform;",
        "provide Vivekium features, including organising job-related information, analysing information supplied in the relevant context and generating reports or insights requested by authorised users;",
        "support candidate communication, assessment, verification and related hiring workflows where enabled and authorised;",
        "respond to enquiries, provide customer support, manage subscriptions, process payments and communicate service-related information;",
        "maintain, secure, troubleshoot and improve the Platform, and understand usage and performance;",
        "conduct feedback activities and market research;",
        "send promotional communications where permitted and, where required, with your consent; you may opt out of marketing communications;",
        "meet legal, regulatory, audit and record-keeping obligations, protect rights and address misuse, disputes or security incidents.",
      ],
      "We use information for the purpose for which it was collected or a compatible purpose permitted by applicable law. We do not treat AI-generated analysis as a substitute for a client's independent evaluation or decision-making responsibility.",
    ]],
    ["4. AI processing and V-HINT Analysis", [
      "Vivekium uses applied artificial intelligence and related technologies to process information provided in the Platform and generate structured analysis, summaries, indicators and reports, including V-HINT Analysis where applicable. Outputs are generated from the information and context available to the Platform and may be incomplete, inaccurate or require human interpretation. They are decision-support information, not a guarantee of a person's future performance, joining, tenure or suitability.",
      "Authorised client users remain responsible for reviewing outputs, considering relevant context, ensuring fair and lawful use, and making employment or business decisions. Personal data should be submitted only where the submitting party has the necessary authority, notices and lawful basis. Where a feature involves speech-to-text, external verification or another additional processing activity, the relevant notice and consent or authorisation will be provided as required by law and the feature's actual configuration.",
      "In an assessment, Vivekium AI interviews the candidate in text and AI analyses the answers to prepare a V-HINT Analysis that is used to assess the candidate for that job. The hiring team for that job may view and download the report and the interview transcript.",
    ]],
    ["5. Consent and legal basis", [
      "We process personal data on the basis of consent where required, to provide services or take steps requested by you, to comply with legal obligations, and on other lawful grounds available under applicable law. Where we rely on consent, you may withdraw it by contacting us. Withdrawal does not affect processing lawfully carried out before withdrawal and may affect our ability to provide a feature or service that depends on the data.",
    ]],
    ["6. Sharing and disclosure", [
      "We do not sell or rent personal data. We may share personal data, to the extent necessary, with:",
      [
        "hosting, cloud infrastructure, software, analytics, communication, payment, customer-support and other service providers acting on our instructions;",
        "background verification or other specialist service providers where the relevant service is requested and appropriately authorised;",
        "the client organisation and its authorised users in connection with the relevant account, hiring requirement or service;",
        "our professional advisers, auditors, insurers and affiliates where reasonably necessary;",
        "government, regulatory, law-enforcement or judicial authorities where required by law or valid legal process, or where necessary to protect rights, safety or the Platform; and",
        "a successor or transaction counterparty in connection with a merger, restructuring, financing, acquisition or transfer of all or part of our business, subject to appropriate safeguards.",
      ],
      "Where service providers process personal data on our behalf, we take steps intended to require appropriate confidentiality and security protections. If personal data is transferred outside India, we will do so subject to applicable Indian law and any restrictions or safeguards then in force.",
    ]],
    ["7. Retention", [
      "We retain personal data only for as long as reasonably necessary for the purposes described in this Policy, to provide the services, resolve disputes, enforce agreements and meet legal, tax, accounting or regulatory requirements. Retention periods may vary by data type, service and the instructions or lawful requirements applicable to a client account. When data is no longer required, we take steps to delete or anonymise it, subject to lawful retention, backup and security requirements.",
      "For assessments and candidate profiles:",
      [
        "Voice: if a candidate speaks, the browser changes the voice into text, on their computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text. The text is kept as the answer, and no voice reaches Vivekium.",
        "Earlier recordings: no video is recorded. A recording kept from an assessment taken before 25 December 2026 is deleted when the job it was made for closes.",
        "Other assessment data for a job: the answers, the interview transcript and the V-HINT Analysis are deleted 30 days after the job closes. Background verification stays in the candidate's account until the candidate deletes the account. During those 30 days the client organisation's hiring team can open them only through the assessment dispute process, except that a V-HINT Analysis the candidate has allowed the employer to download can still be downloaded.",
        "Records that remain after a job closes: the application and its stages, the candidate's consent records and the client organisation's billing entries.",
        "Candidate profile: the profile, resume and applications have no fixed end date. They are kept until the candidate deletes the profile or we act on a deletion request.",
      ],
      "If the candidate becomes an employee, the client organisation may keep the V-HINT Analysis, interview transcript and background verification records. If not, it may keep them only for the period the candidate has chosen, or as a law requires, and must then delete them.",
      "When a candidate deletes their profile, we delete the profile, resume, applications, assessment data, earlier recordings, background verification records and candidate sign-in. Stored files are deleted shortly after the profile. We keep a record that the deletion took place, audit records of actions on the Platform, billing entries that do not name the candidate, and a log of emails sent with the address and content removed. If the same address is also used to sign in for a client organisation, that sign-in is kept. Copies that a client organisation has already downloaded are not removed by the deletion.",
      "Deleted data can remain in backups for a time. Automatic database backups are kept for 7 days, and earlier versions of stored files for 30 days. Database snapshots taken before some system updates are kept until newer ones replace them, so they have no fixed number of days.",
      "Records kept by the hiring company. Vivekium is a platform between the candidate and the hiring company. The hiring company makes the hiring decision, and it decides what to download from the Platform.",
      "The hiring company may keep a candidate's V-HINT report, interview answers, background verification and any other assessment record only as the candidate has agreed in the consent. If the candidate becomes an employee, the company may keep them as part of its employee records.",
      "If the hiring company keeps, shares or uses any record beyond that consent, the hiring company is responsible for it, and not Vivekium. Vivekium is responsible for protecting the records while they are on the Platform, and for deleting them as this Policy says.",
    ]],
    ["8. Security", [
      "We use reasonable technical, organisational and access-control measures designed to protect personal data against unauthorised access, loss, misuse, alteration or disclosure. No internet transmission or storage system can be guaranteed to be completely secure. We will address and notify affected persons and authorities of personal data breaches where and as required by applicable law.",
    ]],
    ["9. Cookies and similar technologies", [
      "The Platform may use cookies and similar technologies to support essential functionality, remember preferences, understand traffic and improve the user experience. You can manage or disable cookies through your browser settings. Some Platform functions may not work properly if certain cookies are disabled.",
    ]],
    ["10. Third-party websites and services", [
      "The Platform may contain links to third-party websites or integrate third-party services. Their privacy practices are governed by their own policies. We are not responsible for third-party websites or services that we do not operate; please review their terms and privacy notices before using them.",
    ]],
    ["11. Your rights and choices", [
      "Subject to applicable law, you may request access to information about personal data processed by us, correction or completion of inaccurate or incomplete data, erasure where retention is no longer necessary or legally required, withdrawal of consent where processing is based on consent, and exercise of other rights available under applicable law. You may also nominate another person where the law provides for that right. Requests may require identity and authority verification, particularly where information relates to a candidate or another individual.",
      "If you are a candidate whose information was submitted by a client organisation, you may also need to contact that organisation regarding its hiring records and decisions. We will assist with requests relating to processing for which Varpitech is responsible, in accordance with applicable law and contractual arrangements.",
      "A candidate who can sign in to the candidate portal can, without writing to us, download a PDF copy of their account, profile, applications, consents and verification requests from the Privacy Consent page, accept or reject each consent on the same page, and delete their profile from the My Profile page. The PDF does not include assessment answers or reports.",
      "For anything else, or if you cannot sign in, write to contact@vivekium.com. Section 12 gives the Grievance Officer's details.",
    ]],
    ["12. Grievance Officer and contact", [
      "For privacy questions, requests or grievances, contact:",
      "Grievance Officer, Varpitech Private Limited",
      "Email: contact@vivekium.com",
      "Address: VARPITECH PRIVATE LIMITED, Survey No. 64, Building No. 9, 13th Floor, Madhapur, Shaikpet, Hyderabad, Telangana, India – 500081.",
      "Telephone: +91 8121 999 603.",
      "We will acknowledge grievances within 48 hours and address them within the period prescribed by applicable law.",
    ]],
    ["13. Changes to this Policy", [
      "We may update this Policy from time to time. The revised version will be published on this page with an updated effective date. Please review it periodically.",
    ]],
    ["14. Cancellation and Refund Policy", [
      "Cancellation: A cancellation request for an order must be sent to contact@vivekium.com as soon as possible. Cancellation may be accepted where the subscription or service has not been activated, provisioned or commenced. Once access has been provisioned, a service has commenced or a report or other deliverable has been generated, cancellation may not be available except where required by law or expressly agreed by Varpitech in writing.",
      "Refund requests: You may request a refund within 7 days of payment by writing to contact@vivekium.com and providing the order details and reason. Approved refunds may be adjusted for services already rendered or consumed, reports or deliverables already generated, non-recoverable third-party charges, government fees and applicable taxes that cannot be recovered. Approved refunds will be processed to the original payment method within 10 working days, subject to payment-provider timelines.",
      "Nothing in this Policy limits rights or remedies that cannot be excluded under applicable law. For cancellation and refund requests, contact contact@vivekium.com or +91 8121 999 603.",
    ]],
    ["15. Company details", [
      "VARPITECH PRIVATE LIMITED",
      "Survey No. 64, Building No. 9, 13th Floor, Madhapur, Shaikpet, Hyderabad, Telangana, India – 500081.",
      "Email: contact@vivekium.com | Telephone: +91 8121 999 603.",
    ]],
  ],
};
