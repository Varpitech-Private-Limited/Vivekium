# Landing page (vivekium.com)

**Status:** current. Released 2026-12-24 (register W-102 to W-105, [evidence](../verification/SITE_REWORK_RELEASE_2026-12-24.md)).
**Source:** the owner's [website build brief of 2026-12-24](website-brief-2026-12-24.md). The pages copy the owner's HTML preview of the same day word for word, except that headings carry no full stop or comma (W-103). Look: [../../DESIGN.md](../../DESIGN.md).
**Precedence:** the later dated owner statement wins.
**Owner, 2026-12-28:** Insights is in the top menu; the Home page shows no rupee saving (only "13 hours of leaders' time"); violet is at most 30% of any screen.

## 1. What the site must do

Explain Vivekium to an organisation that takes decisions about people seriously, and lead to a demo. Tone: calm, precise, confident. Tagline, written the same way everywhere: **Acquire Human Intelligence. Autonomously.**

## 2. Wording rules

- The brief's text is not rewritten, shortened or added to. If it does not fit, the layout changes.
- Never add a client name, logo, testimonial, certificate, integration or number that the brief does not give.
- Never name an internal agent. Never say Vivekium is "first" or "only", except "the first product" of Humalligence Lab.
- The sample report names a fictional person, keeps "Sample, fictional person" or the illustrative note beside it, and grades in words only: Very High, High, Medium, Low, and Confirmed for what was confirmed.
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
- **Footer:** Product (Why and How, V-HINT Analysis, Pricing, FAQ at `/#faq`), Company (Varpitech, Humalligence Lab, Insights, Contact at `/company#contact`, Book Demo), Legal (Privacy and Refund Policy, Terms), the tagline, "A Varpitech Private Limited product." and the copyright line.
- **Hidden:** `/clients` is out of the menu, footer and sitemap and redirects to Home temporarily. Its code is kept.
- **Insights** (W-108): `/insights` and one page per article, from `frontend/lib/insights.ts`. In the top menu (owner, 2026-12-28) and the footer.
- **Permanent redirects:** `/investment` to `/pricing`, `/contact` to `/company#contact`, `/faq` to `/#faq`, `/about` to `/company`.
- **Unknown address:** a 404 page, "We could not find that page", with Home and Contact. Private areas stay protected.
- `/login` and `/company/login` keep today's sign-in; `/privacy` and `/terms` are [LEGAL_PAGES.md](LEGAL_PAGES.md). `/employers` pages still work and are not linked.
- **Still to come (owner):** a 60 to 90 second product film on Home and a photograph of Saravan on Company. No placeholder stands in their place.

## 5. Interaction rules

- The four role tabs on `/why` and the FAQs on `/` (first one open) work by keyboard and touch. The FAQ structured data is built from the same text.
- **Book Demo:** a week of free times read from Cal.com (`app/(public)/demo/slots/route.ts`), shown in IST. Picking a time opens Cal.com's own booking form in a plain iframe, where the visitor gives their details and confirms; its questions are set in Cal.com by the owner. If the free times cannot be read, Cal.com's whole calendar is shown; if it does not load in 25 seconds, a message links to the Cal.com page, and a plain link is always there. Cal.com sends the emails. The booking is stored through a webhook. There is no second form.
- The brief asks for a 30-minute slot and these booking questions: Name, Company, Designation, Work email, Number of roles in a year. Questions and slot length are settings in Cal.com.

## 6. Images

The brief's logo, icon, share image, report pictures, diagrams and Manjunath's portrait are served from `frontend/public/brand/`. Drawings carry the brief's alt text. The sign-in and registration city drawing is violet.

## 7. Plans and prices (C-11)

Prices exclude GST. The plans show as soon as the page opens: the page holds a copy of this list and replaces it with the billing API's list when that arrives (V-48), so a failed read still shows the prices. Change both together. Each button keeps its plan's registration link.

| Plan | Price | Reports | Note |
|---|---|---|---|
| Trial | ₹9,999 | 20 | Valid for 30 days, once for each company |
| Starter | ₹24,000 | 48 | Unused reports roll over for three months |
| Growth (marked Recommended) | ₹52,800 | 110 | Unused reports roll over for three months |
| Scale | ₹1,19,600 | 260 | Unused reports roll over for three months |
| Pro | ₹2,42,000 | 550 | Unused reports roll over for three months |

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
| Product film, Saravan's photograph | To come from the owner |

## 10. Join and Stay (V-53, V-54, V-58)

The public site says "Likely to join" and "Likely to stay for 3 years", never prediction, match or score. The product rules are in [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 18; owner questions O-J1 to O-J5 stay open.
