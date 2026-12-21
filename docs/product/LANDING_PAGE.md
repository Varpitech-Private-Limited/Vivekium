# Landing page (vivekium.com)

**Status:** built in the repository; not deployed from this change. The page content follows the founder's walkthrough of 2026-12-21, which replaces the 19 December and 7 December wording wherever they differ.
**Source:** the landing page guidelines dated 7 December 2026, with the landing prototype (export) and the V-HINT Analysis sample page. Where the rule book and the prototype differ, the rule book wins (the guidelines say so). The guidelines are the owner's document; this page keeps the rules a builder needs and the rulings that apply to them.
**Precedence:** the later dated owner statement wins. Items that conflict with an earlier owner statement are listed in section 6 with the ruling that settles them.

## 1. What the page must do

One job: make a leader want to book a demo. Everything on the page either builds that wish or removes a doubt. The reader is a CEO, MD, functional head, CHRO or hiring manager at a company that fills roles regularly: busy, sceptical of AI claims, not technical. Tone: calm, plain and confident, short sentences, no hype, no jargon.

Promise: **Acquire Human Intelligence, autonomously** (the home h1; headings never end with a full stop). Launch: December 2026; the page itself says "Launching soon" and shows no month (section 10). Site: vivekium.com.

## 2. Wording rules (every line on the page)

| Rule | What to do |
|---|---|
| Plain English | Write for a busy leader. If a word needs explaining, use a simpler one |
| Grades in words | Very High, High, Medium, Low. Never numbers, percentages, stars or letter grades |
| The word "hiring" | Avoid it, except in "hiring manager". Use "filling a role", "the job", "the candidate" |
| "Talent acquisition" | Never use it |
| "First" and "only" | Never claim either |
| Indication, not prediction | "An indication" or "informs". Never "predicts" or "guarantees" |
| Money | Show plan prices only. Never margins, costs or floors |
| Equity | Never promise equity to anyone |
| Other ideas | Do not mention other Varpitech products or ideas on this page |
| Proofs | "Consistent with the candidate's account". Never "verified" or "authentic" |
| BGV | "Awaiting response", never "not responded". "Employer confirmed", never "BGV Verified" |
| People decide | The page must make clear that Vivekium informs and people decide |

Founder rulings of 2026-12-21, pinned by `components/landing/website-spec.test.tsx`: no eyebrow or kicker above a heading; no heading ends with a full stop; never "in words", "in plain words", "fictional candidate", "sample wording", "conversation" as the product (the product nouns are V-HINT Analysis and AI assessment), "Powered by agentic AI" (say "By Applied Agentic AI"), probing questions, or anything about how Vivekium works inside (agents, internal steps, who confirms what, weights). Say what it does and why it matters.

Before launch, search the page text for "hiring" (other than "hiring manager"), "talent acquisition", "first", "only", "predict" and "guarantee". This search is part of the banned-word lint (V-14, pending build).

## 3. Brand layers

Varpitech is the company; Humalligence is the research brand (on the Company page and in decks, with no trademark symbol); Vivekium is the product; V-HINT is the analysis.

## 4. Page structure

Each page opens under the same header (Why, V-HINT Analysis, Company, Investment, Log in, Book Demo) and the same footer.

| Page | Sections, in order |
|---|---|
| `/` | Hero: h1, paragraph, Book a demo and See the V-HINT Analysis, an illustrative render of the report; Why the right appointment is so hard to make (before and after table); How a role moves through Vivekium (five-step stepper); Everything your leaders need to decide, in one report; closing demo band |
| `/why` | Why companies choose Vivekium; What sets Vivekium apart (sticky heading beside a ruled list); Built for every level, from Entry Level to CXO (level table); What your team's week looks like with Vivekium (tabs per role); closing demo band |
| `/report` | The V-HINT Analysis with what every report contains beside the report render; Four parameters and an Overall analysis (expandable panels); Unique to each candidate and each role, and Background verification in the same report; Your data, handled with care; closing demo band |
| `/company` | The company behind Vivekium; What Vivekium does; What we believe; Leadership; Team; Where to find us |
| `/investment` | Plans and prices |
| `/demo` | Book a product demo with the Vivekium team; Already a customer |

`/insights`, `/docs`, `/employers`, `/privacy` and `/terms` are linked from the footer. All of these are served on vivekium.com. `/about` and `/pricing` redirect permanently to `/company` and `/investment` (`frontend/next.config.js`).

Layout: content width at most 1180 px; side gutter at least 16 px; section spacing 56 px on phones up to 112 px on large screens. Paragraphs run the full container width. Everything works at 320 px with no sideways scroll; tables stack each row below 768 px.

## 5. Decided copy and rules

The copy lives in `components/landing/*` and is pinned by `website-spec.test.tsx` and `lib/landing-copy.test.tsx`.

- **Hero:** h1 "Acquire Human Intelligence, autonomously"; a paragraph that introduces the V-HINT Analysis (Vivekium's Human Intelligence Analysis) on first use; buttons "Book a demo" and "See the V-HINT Analysis"; metadata line "By Applied Agentic AI · For Entry Level to CXO roles". No drawing and no animation (the city drawing and U-11 are withdrawn, 2026-12-21).
- **Report render:** an illustrative product view of the V-HINT Analysis for a role (Senior Data Engineer, Managerial). It names no person and carries no "fictional" label; every grade is a word.
- **How a role moves through Vivekium:** define the role with your leaders; match every resume to the job description, with the AI pre-assessment matching each applicant to the role; assess each shortlisted candidate (each candidate's V-HINT Analysis is unique to that person and that role); read the V-HINT Analysis; decide with your people.
- **V-HINT Analysis contents:** Overall analysis; the four parameters by name (Job-based requirements, Functional alignment, Business match, Performance outcomes); facts for the decision; Join and Stay; background verification status. The parameters are imperative statements with an explanation, never questions, and never probing questions or a checks hierarchy. The BGV status is described as part of the report without saying who confirms what.
- **Levels:** Entry Level, Junior, Managerial, Leadership, CXO, in that order.
- **Trust:** what customers get (candidates stay yours, access by role, reports tied to the job, your people decide) and one line: "Candidate data is handled with care, in line with India's Digital Personal Data Protection Act, 2023."
- **Company:** Varpitech copy; beliefs; the founder (Manjunath Sastry Madugula, Founder and CEO) with the owner's Recruitrix.ai sentence word for word; the founding engineer (Saravan Kumar M K) including that he runs his own startup and builds products for clients; Team: "Vivekium is built and run by a team of young engineering graduates under the guidance of the founding engineer."; address "Varpitech Private Limited, Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad". No portraits or initials; a typographic layout. "Humalligence" never carries a trademark symbol.
- **Investment:** h1 "Plans and prices"; "Prices, excluding GST"; plans in section 7.
- **Book Demo:** h1 "Book a product demo with the Vivekium team", two sentences (a 60 minute Google Meet video call), then a week of free times read from Cal.com (`app/(public)/demo/slots/route.ts`), shown in IST. Picking a time opens Cal.com's own booking form in a plain iframe (none of Cal.com's code is in our bundle), where the visitor gives their name, email, company name and a required consent tick, with optional guests, and confirms; those questions are set in Cal.com by the owner. If the free times cannot be read, Cal.com's whole calendar is shown; if it does not load in 25 seconds, a message links to the Cal.com page, and a plain link is always there. Cal.com sends the emails; we build none. The booking is stored through a webhook.
- **Log in:** "Already a customer", with Company sign in and Candidate sign in.
- **Footer:** Vivekium, "Acquire Human Intelligence, autonomously", "By Applied Agentic AI", Varpitech, address, contact@vivekium.com; links to every public page, Privacy and Terms among them; "© 2026 Vivekium. A Varpitech Private Limited product."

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
- Overall phrase set: Highly Matching, Matching, Partly Matching, Not Matching (V-17). Parameter words: Very High, High, Medium, Low (V-18). Next-round set: Proceed, Proceed with focus areas, Hold, Do not proceed (V-29).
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
| 6 | Privacy and Terms pages | LEGAL_PAGES.md; the lawyer's review is recorded before publication |
| 7 | Demo booking | Cal.com booking (section 5); the webhook secret is set before launch |
| 8 | Palette, fonts, progress and motion | V-35 to V-37 |
| 9 | Join and Stay: the finished product and the sample page checked against the page wording | O-J5, open (not checked) |
## 10. Join and Stay (V-53, V-54, V-58)

The public site names Join and Stay as part of the V-HINT Analysis on `/` and `/report` (how likely the candidate is to accept an offer and to stay in the role). It no longer appears on `/investment`. The product rules are in [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 18; owner questions O-J1 to O-J5 stay open.
