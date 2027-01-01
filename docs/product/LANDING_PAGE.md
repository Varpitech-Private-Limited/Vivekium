# Landing page (vivekium.com)

**Status:** current. Released 2026-12-24 (register W-102 to W-105, [evidence](../verification/SITE_REWORK_RELEASE_2026-12-24.md)).
**Source:** the owner's [website build brief of 2026-12-24](website-brief-2026-12-24.md). The pages copy the owner's HTML preview of the same day word for word, except that headings carry no full stop or comma (W-103). Look: [../../DESIGN.md](../../DESIGN.md).
**Precedence:** the later dated owner statement wins.
**Owner, 2026-12-28:** Insights is in the top menu; violet is at most 30% of any screen.
**Owner, 2026-12-29 (change document, Part A):** the page edits in section 11 replace the brief's wording where they differ.

## 1. What the site must do

Explain Vivekium to an organisation that takes decisions about people seriously, and lead to a demo. Tone: calm, precise, confident. Tagline, written the same way everywhere: **Acquire Human Intelligence. Autonomously.**

## 2. Wording rules

- The brief's text is not rewritten, shortened or added to. If it does not fit, the layout changes.
- Never add a client name, logo, testimonial, certificate, integration or number that the brief does not give.
- Never name an internal agent. Never say Vivekium is "first" or "only", except "the first product" of Humalligence Lab.
- The sample report names a fictional person, keeps "Sample, fictional person" beside it, and grades in words only: Very High, High, Medium, Low, and Confirmed for what was confirmed.
- Not used on public pages: Matching, Joining Prediction, Stay Prediction, People & Business Solutions Lab, Popular, "first monthly payment", "Not another AI-powered".
- The product's own grade words are unchanged (V-17).

## 3. Brand layers

Varpitech is the company; Humalligence Lab is its product lab (always that name, no trademark symbol); Vivekium is the first product of the Lab; V-HINT is the analysis.

## 4. Pages

| Page | Address |
|---|---|
| Home | `/` |
| Why and How (anchor `#how-it-works`) | `/why` |
| V-HINT Analysis | `/report` |
| Humalligence Lab | `/humalligence` |
| Pricing | `/pricing` |
| Company (anchor `#contact`) | `/company` |
| Book Demo | `/demo` |

The sections of each page, in order, are those of the brief.

- **Header:** Home, Why and How, V-HINT Analysis, Humalligence Lab, Pricing, Insights, Company, then Login and the Book Demo button. All fit on one line from 1141 px wide. No drop-down menus. On a phone: logo, Book Demo and a menu button.
- **Footer:** Product (Why and How, V-HINT Analysis, Pricing, FAQ at `/#faq`), Company (Varpitech, Humalligence Lab, Insights, Contact at `/company#contact`, Book Demo), Legal (Privacy and Refund Policy, Terms), the tagline, the company name and address in four lines, and the copyright on one line.
- **Hidden:** `/clients` is out of the menu, footer and sitemap and redirects to Home temporarily. Its code is kept.
- **Insights** (W-108): `/insights` and one page per article, from `frontend/lib/insights.ts`. In the top menu (owner, 2026-12-28) and the footer.
- **Permanent redirects:** `/investment` to `/pricing`, `/contact` to `/company#contact`, `/faq` to `/#faq`, `/about` to `/company`.
- **Unknown address:** a 404 page, "We could not find that page", with Home and Contact. Private areas stay protected.
- `/login` and `/company/login` keep today's sign-in; `/privacy` and `/terms` are [LEGAL_PAGES.md](LEGAL_PAGES.md). `/employers` pages still work and are not linked.
- **Home film:** `/assets/film/vivekium-film-v4.mp4` with its poster (owner, 2026-12-29: five levels and 46 hours, in picture and voice). The email film is only for emails and is not on the site.
- **Still to come (owner):** a photograph of Saravan on Company. No placeholder stands in its place.

## 5. Interaction rules

- The four role tabs on `/why` and the FAQs on `/` (first one open) work by keyboard and touch. The FAQ structured data is built from the same text.
- **Book Demo:** a week of free times read from Cal.com (`app/(public)/demo/slots/route.ts`), shown in IST. Picking a time opens Cal.com's own booking form in a plain iframe, where the visitor gives their details and confirms; its questions are set in Cal.com by the owner. If the free times cannot be read, Cal.com's whole calendar is shown; if it does not load in 25 seconds, a message links to the Cal.com page, and a plain link is always there. Cal.com sends the emails. The booking is stored through a webhook. There is no second form. The page's own Request a demo form asks for the name, company, designation, official email, official mobile number, roles in a year and an optional message of up to 500 characters (change document of 2026-12-31); designation, mobile, roles and message travel to Cal.com in the booking notes, and the webhook keeps only the message, shown on the admin bookings screen.
- The brief asks for a 30-minute slot and these booking questions: Name, Company, Designation, Work email, Number of roles in a year. Questions and slot length are settings in Cal.com.

## 6. Images

The brief's logo, icon, share image, report pictures, diagrams and Manjunath's portrait are served from `frontend/public/brand/`. Drawings carry the brief's alt text. The sign-in and registration city drawing is violet.

## 7. Plans and prices (C-11)

Prices exclude GST. The plans show as soon as the page opens: the page holds a copy of this list and replaces it with the billing API's list when that arrives (V-48), so a failed read still shows the prices. Change both together. Each button keeps its plan's registration link.

The Pricing page shows five cards in one row (one below the other on a phone), Growth marked RECOMMENDED (`.plancards` in `app/(public)/site.css`; change document of 2026-12-31, section 6).

| Plan | Price | Total credits | Button |
|---|---|---|---|
| Trial | ₹9,999 | 20 | Start Trial |
| Starter | ₹24,000 | 48 | Buy Now |
| Growth RECOMMENDED | ₹52,800 | 110 | Buy Now |
| Scale | ₹1,19,600 | 260 | Buy Now |
| Pro | ₹2,42,000 | 550 | Buy Now |

Below the cards: "GST is additional, as applicable." only. Then "Included in every plan" with four points, the fourth being "Credits are used based on the job level you select when creating the job.", and four questions. The page shows no credits per level, no reports per level and no "1, 2 or 4". The plan finder asks for the job level, the hires and the candidates for each hire, and shows one plan with its Buy Now or Start Trial button only after ENTER or the Enter key (`lib/plan-finder.ts`). Buy Now opens `/company/login?plan=<id>`.

The Trial is available once per company (owner, 2026-12-21).

## 8. Build notes

- Pages: `frontend/components/site/v/`, copied from the owner's HTML preview. Drawings: the owner's images in `frontend/public/brand/drawings/`.
- Light only (W-104). Works at 375px with no sideways scrolling.
- Nothing animates on load or scroll; transitions stop under reduced motion.
- Accessibility: visible focus ring on every interactive element; text contrast passes; images carry the brief's alt text; tables have real headers.

## 9. Open before release

| Item | State |
|---|---|
| Privacy and Terms edits | Separate commit for the lawyer (LEGAL_PAGES.md section 7); review open (O-L1) |
| Demo booking | 30-minute slot, questions and public holidays are set in Cal.com by the owner |
| Saravan's photograph | To come from the owner |

## 10. Join and Stay (V-53, V-54, V-58)

The public site says "Likely to join" and "Likely to stay for 3 years", never prediction, match or score. The product rules are in [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 18; owner questions O-J1 to O-J5 stay open.

## 11. Change document of 2026-12-29 (Part A)

| Page | Change |
|---|---|
| Home | "What one managerial role can save" (13 hours) is replaced by "What your hiring team gains": "You already spend about ₹6.8 lakh a month to make 6 managerial hires.", the large line "Vivekium costs about 8% of that, and gives your team back 46 hours every month." and the note "Example at ₹20 lakh yearly pay, with 10 candidates for each hire. Present cost includes hiring team time, job portals, ATS and agency fees for 2 of the 6 hires." The sample reads "Managerial level." FAQs: consent no longer names a photo; data protection ends "If a candidate does not become an employee, the company may keep the V-HINT report, interview answers and background verification only for the period the candidate has chosen."; "What does it cost?" is the owner's new answer |
| Pricing | Section 7 above. Removed: the reports-per-level columns, the "Credits for each job level" table and its note, "Why do higher levels use more credits?" |
| Why and How | Step 2 says "the level"; "Built for every level from Entry Level to CXO" shows only the five level names in one row (the six-grade table and its paragraph are gone) |
| V-HINT Analysis | "Managerial level."; the card "Keeping the report" carries the owner's keeping rule; the downloaded-report line is removed from "Removed after the job closes" |
| Privacy and Terms | [LEGAL_PAGES.md](LEGAL_PAGES.md) section 12 |

The guard is `lib/landing-copy.test.tsx` ("the change document of 2026-12-29"): no "photo", "Senior", "six", "13 hours", "Managerial grade" or "every grade from" on a public page or in the legal pages, the plan table's columns and rows, and the v4 film. One known exception: the Home diagram's alt text "Six views of a person come together in one V-HINT Analysis" names its own picture, and the owner gave no new words for it.

## 12. Change document of 2026-12-31 (Part A, sections 1 to 5)

| Page | Change |
|---|---|
| Every page | The footer shows "Varpitech Private Limited / 13th Floor, Building No. 9, / Raheja Mindspace, Madhapur, / Hyderabad, Telangana 500081" in place of the product line |
| Home | Seven FAQ answers are the owner's new ones; question 5 reads "Does Vivekium recommend whom to select?". The page and its FAQ structured data are both rendered from `FAQS` in `components/site/v/content.ts` |
| Why and How | The five levels are cards with an icon above the name |
| V-HINT Analysis | The illustrative line, the "Pay" row and the matching-consent line are gone; "Experience" reads "BGV"; the seven boxes have icons and new text. "One company, one job" is the one public heading with a comma (the owner's words) |
| Humalligence Lab | A white "Share a challenge" button and the address contact@vivekium.com beside it |
