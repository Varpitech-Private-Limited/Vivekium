# Landing page (vivekium.com)

**Status:** built in the repository; not deployed from this change. The wording is the 7 December rule book; the shape (home page with the city drawing and the screen carousels, plus sub-pages) is U-11, 2026-12-11. Section 10 (Join and Stay, 2026-12-11) is built and released, 2026-12-14 ([../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md](../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)).
**Source:** the landing page guidelines dated 7 December 2026, with the landing prototype (export) and the V-HINT Analysis sample page. Where the rule book and the prototype differ, the rule book wins (the guidelines say so). The guidelines are the owner's document; this page keeps the rules a builder needs and the rulings that apply to them.
**Precedence:** the later dated owner statement wins. Items that conflict with an earlier owner statement are listed in section 6 with the ruling that settles them.

## 1. What the page must do

One job: make a leader want to book a demo. Everything on the page either builds that wish or removes a doubt. The reader is a CEO, MD, functional head, CHRO or hiring manager at a company that fills roles regularly: busy, sceptical of AI claims, not technical. Tone: calm, plain and confident, short sentences, no hype, no jargon.

Promise: **Acquire Human Intelligence. Autonomously.** Launch: December 2026; the page itself says "Launching soon" and shows no month (section 10). Site: vivekium.com.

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

Before launch, search the page text for "hiring" (other than "hiring manager"), "talent acquisition", "first", "only", "predict" and "guarantee". This search is part of the banned-word lint (V-14, pending build).

## 3. Brand layers

Varpitech is the company; Humalligence is the brand (in the hero eyebrow and decks, with no trademark symbol); Vivekium is the product; V-HINT is the analysis. "Humalligence" is new to the repository; it is not used in code today.

## 4. Page structure

Each page opens under the same header (Why, V-HINT Analysis, Company, Investment, Log in, Book Demo) and the same footer (U-11).

| Page | Sections, in order |
|---|---|
| `/` | Hero over the city drawing; the curved screen band; the product walkthrough (U-05); links into each page beside the fictional sample card |
| `/why` | Why Vivekium; Four parameters; Performance outcomes; Applied agentic AI (the seven agents) |
| `/report` | V-HINT Analysis with two sample candidates; BGV inside the report, and trust |
| `/company` | Company |
| `/investment` | Plans and prices |
| `/demo` | Book Demo; Log in |

`/pricing`, `/about`, `/insights`, `/docs`, `/employers`, `/privacy` and `/terms` are linked from the footer. All of these are served on vivekium.com.

Layout: content width at most 1180 px; side gutter at least 16 px; section spacing 56 px on phones up to 112 px on large screens. Everything works at 400 px with no sideways scroll. Grids collapse to one column below 920 px.

## 5. Decided copy and rules

These are the owner's exact lines. Copy in the guidelines marked as final is reproduced in the prototype and must match it word for word.

- **Hero:** eyebrow "Humalligence · For the leaders who own the hire"; headline "Acquire Human Intelligence. Autonomously."; line "Evidence-based. Business-matched. Applied agentic AI."; buttons "Book Demo" and "See a sample analysis"; quiet line "Nothing is assessed until your team has locked the role."
- **Sample card:** "V-HINT Analysis · Sample · fictional candidate", Priya N., Senior Data Engineer. Always labelled as a fictional sample. It sits below the walkthrough on the home page, because the city drawing holds the cover (U-11).
- **Why Vivekium:** "Most systems rank people. You still have to know them." Left card: the job description, a keyword match, a ranking with no reasons, a meeting that starts from zero. Right card: what leadership is building toward, what the function still lacks, what the role will be judged on after joining, what each candidate has actually done.
- **Four parameters:** job-based requirements (from the hiring manager), functional alignment (from the functional head), business match (from the MD or CEO), performance outcomes (what the role is judged on). Overall analysis: "The first thing you read." One chart and one phrase in words, with a suggestion for the next round.
- **Performance outcomes:** "No target is ever shown to a candidate. Their answer is their own history." Sample rows show Reached, Not clear and Not reached.
- **V-HINT Analysis:** two sample candidates (Priya N. and Daniel R., both Senior Data Engineer) switch with tabs. The left card is the Overall analysis; the right card holds the four parameters, probing questions, facts, the decision and the BGV section, in that order. The note under the report: "Fictional candidates and sample wording. V-HINT gives an indication. People make the decision."
- **Seven agents:** Drishti, Bodha, Sutra, Yukti, Vaada, Miti, Siddhi, each with its one-line role. Closing: "Vivekium's agentic AI matches people to your business. You make the call."
- **BGV and trust:** "Confirmed by the people who were there." Requests on day 0, 3 and 6; window closes day 7; summary day 8; notice per reply; late replies added with their date; "Awaiting response". Note: "Employer-confirmed information. It does not replace statutory background checks where your policy requires them." Trust points: consent step by step; one job only; download with consent; gone when the job closes; only your candidates; people decide.
- **Company:** "Built by a leader who has sat in the chair." Founder: Manjunath Sastry Madugula. Founding engineer: Saravan Kumar M K. Technical team line. Address and contact. Founder and engineer cards show initials in a circle until each person confirms their text and consents to photographs (V-41).
- **Investment:** "Capacity for the reports you actually need." Plans in section 7.
- **Book Demo:** "Thirty minutes. One role." Fields: name, work email, mobile number (+91), company, the role you would run first, preferred date, preferred time (IST). Button "Book my demo". Name and a valid work email are required; if either is missing: "Add your name and a work email so we can confirm the slot." The form sends the request to the Vivekium team, who reply by email with a time and a meeting link (the mail stack is T-03).
- **Log in:** "Continue to your workspace." Fields: work email, password, sign in.
- **Footer:** Vivekium, Varpitech, address, contact@vivekium.com; links to every public page, Privacy and Terms among them (U-11); "© 2026 Vivekium. A Varpitech Private Limited product." Privacy and Terms pages must exist before launch (see [LEGAL_PAGES.md](LEGAL_PAGES.md)).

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

Excluding GST. Each plan is a fixed number of reports. Rollover: unused reports roll over for three months. No seats; no limits on jobs, recruiters or candidates. Every feature and all seven agents on every plan.

| Plan | Price | Reports | Note |
|---|---|---|---|
| Trial | ₹9,999 | 20 | One-time purchase |
| Starter | ₹24,000 | 48 | Reports roll over for three months |
| Growth (marked Popular) | ₹52,800 | 110 | Reports roll over for three months |
| Scale | ₹1,19,600 | 260 | Reports roll over for three months |
| Pro | ₹2,42,000 | 550 | Reports roll over for three months |

Rulings: the pricing copy's "End-to-end talent acquisition tool" is replaced by a plain phrase, and the cost line is reworded (V-40). The price source is the billing API (V-48). One credit covers a V-HINT Analysis and its BGV section (V-39).

## 8. Build notes

- Real pages as in section 4, never one scroll with anchors (U-11). Light and dark themes through colour tokens, never fixed colours.
- The walkthrough screens (`showcase-screens.tsx`) and the band images (`public/landing/`) show current facts: words for grades, no progress bar, fictional people.
- Sample data in one data object (two candidates). The kite chart, meters, stamps, facts and BGV status are drawn from it.
- Overall phrase set: Highly Matching, Matching, Partly Matching, Not Matching (V-17). Parameter words: Very High, High, Medium, Low (V-18). Next-round set: Proceed, Proceed with focus areas, Hold, Do not proceed (V-29).
- No grade is stored or shown as a number on this page.
- The demo and log-in forms are preview-only until the back end is ready (Saravan, item 7 of the guidelines).
- Accessibility: visible focus ring on every interactive element; text contrast passes in both themes; charts carry a text description; animations stop under reduced motion.

## 9. Before launch

| # | Item | Ruling or remaining step |
|---|---|---|
| 1 | Overall phrase set and the next-round labels | V-17, V-18, V-29 |
| 2 | Pricing copy and cost line | V-40 |
| 3 | Per-job reports, portable BGV | V-20 (per job only) |
| 4 | DPDP wording for consent, download and removal | V-21 ruled; the lawyer checks the wording (LEGAL_PAGES.md section 3) |
| 5 | Founder and engineer photographs | V-41: initials until each person confirms and consents |
| 6 | Privacy and Terms pages | LEGAL_PAGES.md; the lawyer's review is recorded before publication |
| 7 | Demo and log-in back end | Build step 9 of the phase 4 plan; waits for T-03 (email) |
| 8 | Palette, fonts, progress and motion | V-35 to V-37 |
| 9 | Join and Stay: the finished product and the sample page checked against the page wording | O-J5, open (not checked) |

## 10. Join and Stay (V-53, V-54, V-58)

**Status:** built and released to production on 2026-12-14 ([../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md](../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)); `https://vivekium.com/report` serves the block. Owner questions O-J1 to O-J5 stay open. **Source:** the owner's "Join and Stay: landing page and product embedding", 2026-12-11. The locked wording of V-54 is used exactly; the product rules are in [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 18.

| Place | Change |
|---|---|
| "What you get" list | Add one line: "Join and Stay: how likely the person is to join, and to stay for the years you choose." |
| How it works | After the step where the client gets the analysis, add: "The analysis also shows Join and Stay." |
| New block | Titled "Will they join? Will they stay?", with the paragraph and three points below, and a drawn report picture |
| Sample report page (`/report`) | The Join and Stay section for the sample candidate, below |
| Pricing | No change. Same report, same credit (one credit, V-39; confirmed 2026-12-16, W-49) |
| FAQ | None: the page has no FAQ section. The three answers are kept below for later (V-58) |

"What you get" and "How it works" are the names on the owner's page; this repository's page had no section by either name on 2026-12-14, so each line goes where the page does that job.

**The new block.**

> Will they join? Will they stay?
>
> Every V-HINT Analysis shows how likely the person is to join, and how likely to stay for the years you choose. You set the years. We grade both in words, using what the candidate told us. It is a guide for your decision, not a promise.
>
> - You choose how long you want the person to stay: 1, 2, 3, 5 years or your own number.
> - We ask each candidate what keeps them in a job, and why they left past jobs.
> - You see where the role fits what the candidate needs, and where it falls short.

The report picture is drawn in the site's style (standing palette, V-35; no animation on load, V-37): the title "Join and Stay", the two lines with their word grades, and the footnote "Based on what the candidate told us. Not a promise." under both. No number anywhere.

**Sample report page.** The Join and Stay section for Priya N. sits after the decision and before the BGV section, drawn from the same sample data object (section 8). The two paragraphs are the owner's, word for word:

> Likely to join: High
>
> Priya’s notice period is longer than the date you need, but she is open to a buy-out. She has no other offer in progress and calls this role her first choice. Her pay ask is within your range. Her current employer may counter-offer, and she has not ruled it out. Confirm her decision in the final round.
>
> Likely to stay for 3 years: Medium
>
> Priya wants growth into a team lead role and a strong manager. This role offers the team lead path in about two years, and the manager style she describes is offered. The pay path is only partly offered. She says she left her last two jobs after about two years, both times for growth. A clear growth plan in the first year will matter for her.

The footnote sits under both lines. Under the stay paragraph, four items:

| Item | What it shows | In the sample |
|---|---|---|
| Top three drivers | The candidate's own words, each marked Fits, Partly fits or Falls short against what the role offers | Growth: Fits. Manager style: Fits. Pay path: Partly fits |
| Tenure pattern | From the candidate's account, tagged "From the candidate" until a BGV reply changes it to "Confirmed by employer" | The last two jobs, about two years each, "From the candidate" |
| Reasons for leaving | As the candidate stated them. Not verified | Growth, both times |
| Next-round questions | Two or three plain questions for the interviewers | Two or three, from the facts above |

**Rules for this block and the sample.** Always "Likely to", always with the footnote. Never the words prediction, match or score in the new copy. No agent names, no cost or margin figure. Grades in words only. The page keeps the words "Launching soon" and shows no month.

**FAQ answers, kept for later.** Not on the page (V-58).

- Is it a promise? No. It is based on what the candidate told us.
- Who sets the number of years? You do, when the role is locked.
- Does the candidate see the years? No. The candidate is never told the years or the date you need them.
