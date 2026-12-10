# Legal pages: decided content and remaining checks

**Status:** decided, pending build. Nothing here is published. Privacy and Terms must exist before launch (see [LANDING_PAGE.md](LANDING_PAGE.md), section 5, footer).
**Rule:** decisions are in [../decisions/REGISTER.md](../decisions/REGISTER.md) (V-16, V-20 to V-27, V-32 to V-34, V-44). Placeholders in square brackets are not yet filled.

## 1. The agreed text

- **One set on both the product and the website** (V-25), built from the product set: Terms of Use and Privacy Policy, 5 November 2026. The website set's template text is not used.
- **Company:** Varpitech Private Limited (V-22). Product name: Vivekium.
- **Registered office:** the address on the company's registration certificate (V-23), checked against the certificate before publishing. Contact office: WeWork, Tower 9, Raheja Mindspace, Hitec City, Hyderabad 500081.
- **Contact address:** contact@vivekium.com (U-09). No personal address appears in any legal text.
- **Grievance officer:** the person named in the website set (V-32). Name and title are written into the text at publication.
- **Report name:** V-HINT Analysis, for every report (V-16).
- **Liability cap:** the amount paid in the 12 months before the claim (V-33).
- **Minimum age:** 18 or older (V-34).
- **Refunds:** pro-rata for unused reports; no refund for reports already used (V-24). The website's 7-day clause is not used.
- **Portable BGV:** not used. Each job requests its own background checks (V-20).
- **Government numbers:** the facts section asks only yes or no for PAN, Aadhaar and PF/UAN. The privacy text says the numbers are not collected (V-26).
- **Hosting:** Mumbai (`ap-south-1`) (I-30).
- **Processors:** OpenAI and Voyage are named, with their countries, and their retention settings are recorded (V-44).
- **BGV offer gate:** a person marks each employer verified before an offer. The portal shows "Employer confirmed" or "Awaiting response" (V-27).

## 2. Placeholders to fill before publishing

- Effective date.
- Products or services offered.
- Third-party services.
- Cancellation window and any items that cannot be cancelled.
- Encryption at rest, as the hosting design states it.
- Analytics cookies, if any.
- Grievance officer name, title and response period (V-32 gives the person; the period is still blank).

## 3. Wording the lawyer checks

- The consent sentence for each candidate's use.
- The download window and removal wording against the Digital Personal Data Protection Act, 2023 (V-21).
- The processor disclosure and the retention wording for OpenAI and Voyage (V-44).
- The ESI pay threshold and the government-number wording (V-26).
- The retention periods for invoices, logs and reports, as the terms state them.

## 4. Before publishing (checklist)

1. Every placeholder in section 2 is filled or removed.
2. The grievance officer is named.
3. The lawyer's review is recorded in `docs/verification/`.
4. The report is named V-HINT Analysis in the agreed text.
5. Every contact address is contact@vivekium.com. No personal address remains.
6. The banned-word lint (V-14) runs on the agreed text.
