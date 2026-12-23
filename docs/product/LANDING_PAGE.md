# Landing page (vivekium.com)

**Status:** current. Released to production on 2026-12-22 ([record](../verification/OWNER_SPECS_RELEASE_2026-12-22.md)).
**Source:** the owner's website text and the Website Visual & Content Implementation Brief (both 2026-12-21). They replace the walkthrough copy of the same day and the guidelines of 7 December 2026 wherever they differ. The text is kept, page by page, in `frontend/components/landing/__fixtures__/website-copy.json`.
**Precedence:** the later dated owner statement wins. Section 6 lists earlier conflicts and the ruling that settles each.

## 1. What the site must do

Explain Vivekium to an organisation that takes decisions about people seriously, and lead to a demo. Tone: calm, precise, confident. Positioning: **Acquire Human Intelligence, autonomously**. Central language: Human Intelligence and Applied AI, never a generic hiring, ATS, sourcing or assessment tool.

## 2. Wording rules

- The owner's text is used word for word. Two edits only: an em dash becomes a comma, and a heading does not end with a full stop. `website-copy.test.tsx` checks every sentence and lists what is left out, with the reason.
- The levels table and the team's week on `/why`, the beliefs on `/company` and the data care section on `/report` are kept from the earlier site, below the owner's new text.
- Each page has one job (specification section 7): human judgement is explained on `/why`, evidence and data care on `/report`, the 100+ interactions once per page. Not every candidate gets an analysis: it follows a completed assessment on a job whose V-HINT settings are locked.
- V-HINT has four core parameters: Job-based Requirements, Functional Alignment, Business Match, Performance Outcomes. Overall Analysis is their consolidated view, never a fifth. Joining Prediction, Stay Prediction and Background Verification are additional decision insights, always drawn apart from the four.
- Grades are words: Highly Matching, Matching, Partly Matching, Not Matching (W-94, built, release pending; the live site still shows Very High to Low on the sample's parameters). Joining and stay keep Very High, High, Medium, Low. Never a number, percentage or star.
- Never invent a client, logo, testimonial, metric, award, partnership or capability. The 100+ leaders informed the thinking; the site never says they endorsed or co-developed anything.
- Never name an internal agent, prompt, weight or workflow.
- Still refused: "talent acquisition", "predicts", "guarantee", "verified", "authentic", "By Applied Agentic AI" (`landing-copy.test.tsx`, `website-spec.test.tsx`). "Hiring", "first", "only" and "Prediction" appear only where the owner's text uses them.
- No kicker above a heading, and no invented article, date or author on Insights.

## 3. Brand layers

Varpitech is the company; Humalligence is its People & Business Solutions Lab (no trademark symbol); Vivekium is the first major product to emerge from it; V-HINT is the analysis.

## 4. Page structure

Every page has the same header and footer.

- **Header (W-88):** Home, then three menus, Product, Company and Start, and the Book Demo button, which stays in view on a phone. The menus open by mouse, keyboard and touch, and close on Escape, on a press outside and on a choice. On a phone the same groups stand open behind one button. No registration link and no separate portal logins.
- **Footer:** Home, then Product, Company, Start and Legal (Privacy & Refund Policy, Terms), every link always in view. Never a drop-down or an accordion. The header and the footer draw one list, `app/(public)/site-nav.ts`.
- **Book Demo:** one button, `components/landing/book-demo-button.tsx`, in the header, the hero and the closing band of a page. It has one label and one look; the sentence beside it may vary.

| Page | Sections, in order |
|---|---|
| `/` | Hero with the artwork (V01); the connected process in eight stages (V02); a different starting point; activity beside applied intelligence (V03); the V-HINT Analysis with an illustrative report (V04); for organisations; closing demo band |
| `/why` | Opening, with the relationship between the individual, role, function, business and outcomes; five distinctions; organisational relevance; How Vivekium Works (`#how-it-works`) with the additional insights; human judgement; every level from Entry Level to CXO (W-57); the team's week, one tab per role; closing band |
| `/report` | Opening beside the sample report (V04); four parameters into Overall Analysis, and the additional insights apart (V05); evidence to a human decision (V06); your data, handled with care; closing band |
| `/humalligence` | Opening; why it exists; the five-step loop (V07); the 100+ interactions; lineage (V08); a continuing foundation; closing band |
| `/company` | Varpitech; Vivekium; approach to innovation with the lineage (V08); leadership; team; what we believe; address |
| `/insights` | Four article directions |
| `/clients` | Opening with an industry-neutral drawing (V09); for organisations exploring; what they can explore; closing band |
| `/investment` | Plans & Pricing. The address stays; `/pricing` redirects to it |
| `/demo` | What the demo is, then the booking calendar |
| `/login`, `/company/login` | "Login to Vivekium" with three choices, Varpitech, Client and Candidate, above the form of the one chosen |
| `/privacy`, `/terms` | [LEGAL_PAGES.md](LEGAL_PAGES.md) |

`/employers` and each employer's page still work and are not in the header or footer. `/about` redirects to `/company`, `/docs` to `/why`.

## 5. Interaction rules

- A process (`step-explorer.tsx`) opens one step at a time: in a row or a ring from 768 px, and as a vertical list on a phone. Previous and Next stand under it.
- The sample report (`report-preview.tsx`) opens on Overall Analysis. Choosing a part explains it and marks its axis on the chart. It names nobody and says "Illustrative presentation only".
- Every step and explanation is in the page's HTML, and `RevealWithoutScript` shows them all when scripts do not run. Nothing plays by itself; transitions stop under reduced motion.
- **Book Demo:** a week of free times read from Cal.com (`app/(public)/demo/slots/route.ts`), shown in IST. Picking a time opens Cal.com's own booking form in a plain iframe, where the visitor gives their details and confirms; its questions are set in Cal.com by the owner. If the free times cannot be read, Cal.com's whole calendar is shown; if it does not load in 25 seconds, a message links to the Cal.com page, and a plain link is always there. Cal.com sends the emails. The booking is stored through a webhook. There is no second form.
- **Leadership:** the founder and the founding engineer, with their LinkedIn profiles. No portraits or initials.

## 6. Rulings on conflicts with earlier owner statements

| Earlier statement | Rule book, 7 December | Ruling |
|---|---|---|
| U-10 (no progress bar anywhere) | "BGV day strip" in the build notes | Words only, such as "Day 4 of 7" (V-36) |
| U-01 (no animation on load) | The kite chart "grows in on load" | No animation on load; the chart is shown in its final state (V-37) |
| P-10 (navy is structure, teal is evidence, text never grey, no gradient) | Navy ink, violet and cyan accents, grade colours, muted grey support text | The standing palette stays; the guideline palette is not used (V-35) |
| U-06 (dark is black and white, not navy and teal) | Dark bands in navy (#0A0F22 to #111A36) | The standing palette stays, with its navy dark bands (V-35) |
| DESIGN.md typography | Bricolage Grotesque, Source Sans 3, IBM Plex Mono | DESIGN.md stands (V-35) |
| Price source (earlier open question) | Figures as in section 7 | Figures are C-11; the billing API is the single price source (V-48) |
| Founder portraits (earlier open question) | Initials until photographs are supplied | Initials until each person confirms their text and consents (V-41) |
## 7. Plans and prices (C-11)

Prices exclude GST. The plans show as soon as the page opens: `/investment` holds a copy of this list and replaces it with the billing API's list when that arrives, so a failed read still shows the prices. Change both together. The line under each plan's report count is the plan's `label` when the billing API sends one, otherwise the same wording below. Under the plans, and in the Terms: "Reports you have not used roll over for a maximum of three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once per company and is valid for 30 days." Then "Every feature on every plan." and "No seats. No limits on jobs, recruiters or candidates."

| Plan | Price | Reports | Note |
|---|---|---|---|
| Trial | ₹9,999 | 20 | First Time Purchase; Valid for 30 days |
| Starter | ₹24,000 | 48 | Reports roll over for three months |
| Growth (marked Popular) | ₹52,800 | 110 | Reports roll over for three months |
| Scale | ₹1,19,600 | 260 | Reports roll over for three months |
| Pro | ₹2,42,000 | 550 | Reports roll over for three months |

Rulings: the price source is the billing API (V-48). The Trial is available once per company (owner, 2026-12-21).

## 8. Build notes

- Real pages as in section 4, never one scroll with anchors. Light and dark themes through colour tokens, never fixed colours.
- The report render's data is one object (`sample-analysis.ts`); the kite chart is drawn from it.
- One phrase set for the overall and the four parameters: Highly Matching, Matching, Partly Matching, Not Matching (V-17, W-94). Next-round set: Proceed, Proceed with focus areas, Hold, Do not proceed (V-29).
- No grade is stored or shown as a number on these pages.
- Interaction is limited to expand and collapse, tabs and hover. Nothing animates on load or scroll; transitions stop under reduced motion.
- Accessibility: visible focus ring on every interactive element; text contrast passes in both themes; charts carry a text description; tables have real headers.

## 9. Before launch

| # | Item | Ruling or remaining step |
|---|---|---|
| 1 | Overall phrase set and the next-round labels | V-17, V-18, V-29 |
| 2 | Pricing copy and cost line | V-40 |
| 3 | Per-job reports, portable BGV | V-20 (per job only) |
| 4 | DPDP wording for consent, download and removal | V-21 ruled; the lawyer checks the wording (LEGAL_PAGES.md section 3) |
| 5 | Founder and engineer photographs | V-41: initials until each person confirms and consents |
| 6 | Privacy and Terms pages | LEGAL_PAGES.md; released on the owner's instruction, the lawyer's review is open (O-L1) |
| 7 | Demo booking | Cal.com booking (section 5); the webhook secret is set before launch |
| 8 | Palette, fonts, progress and motion | V-35 to V-37 |

## 10. Join and Stay (V-53, V-54, V-58)

The site shows Joining Prediction and Stay Prediction as two separate additional insights, and "Join & Stay" once on `/`, in the owner's words. The product rules are in [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 18; owner questions O-J1 to O-J5 stay open.
