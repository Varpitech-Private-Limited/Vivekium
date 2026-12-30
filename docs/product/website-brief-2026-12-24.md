# Vivekium website update: build brief for Claude

**Status:** current. **Reviewed:** 2026-12-24 (copied from the owner's brief; register W-102). The text is verbatim. The sections on how to use the document, the instructions to Claude and the image placeholders are left out. What is built is described in [LANDING_PAGE.md](LANDING_PAGE.md) and [../../DESIGN.md](../../DESIGN.md).

Prepared for Saravan Kumar M K, on behalf of Manjunath Sastry Madugula. 24 December 2026.

**Superseded in part:** the owner's change document of 2026-12-29 replaces the Home savings section, the film, the six-grade text and table, the photo wording and the Pricing tables; what is live is in [LANDING_PAGE.md](LANDING_PAGE.md) section 11.

## Images in this document

| File | Where it is used |
| --- | --- |
| vivekium-logo.png | Navigation, footer, login, registration and emails. On dark areas, place it on a white panel. |
| vivekium-icon.png | Small icon, loading state and sample report |
| favicon-512.png | Browser and app icon in all needed sizes |
| share-image.png | Link preview image (1200 × 630), in place of the current one |
| manjunath-photo.jpg | Company page, Leadership |
| vhint-report-short.png | Home, opening section |
| vhint-report-full.png | V-HINT Analysis page, opening section |
| six-views-diagram.png | Home, “One report. Reasons, not scores.” |
| varpitech-family-diagram.png | Company page, opening section. It has a transparent background. |
| step-1-understand.png | Home, step 1 |
| step-2-agree.png | Home, step 2 |
| step-3-talk.png | Home, step 3 |
| step-4-weigh.png | Home, step 4 |
| step-5-read.png | Home, step 5 |
| role-ceo.png | Why and How, tab CEO and business heads |
| role-chro.png | Why and How, tab CHRO and HR leaders |
| role-manager.png | Why and How, tab Hiring managers |
| role-recruiter.png | Why and How, tab Recruiters |
| lab-scene.png | Humalligence Lab, large picture under the opening section |
| demo-call.png | Book Demo, under “What you can discuss” |

The sample report shows a fictional person. Always keep the words “Sample, fictional person” or the existing illustrative note beside it.

## Drawings

These eleven drawings belong to one set. Keep them as they are. Do not recolour them, and do not mix in but the images of people are very mid, so build a ui component library of human silhouttes which look realistic like real human silhouette shadows. I gave one for reference, just for reference, don’t exactly follow that but for inspiration, you can style them with our brading color palette, make many more and interesting and relevant ones.

step-1-understand.png. Alt text: A business leader looks at where the business is going

step-2-agree.png. Alt text: A function head and a hiring manager agree and lock the role

step-3-talk.png. Alt text: A candidate has a natural conversation

step-4-weigh.png. Alt text: Evidence and open questions are weighed

step-5-read.png. Alt text: A leader reads one clear report with the reasons

role-ceo.png. Alt text: A chief executive with a clear view of where the business is heading

role-chro.png. Alt text: An HR leader reads every person on the same four parameters

role-manager.png. Alt text: A hiring manager meets a candidate with the evidence and the open questions in hand

role-recruiter.png. Alt text: A recruiter brings leaders one clear analysis instead of a pile of CVs

lab-scene.png. Alt text: Leaders share real challenges, the Lab studies them, and a product takes shape

demo-call.png. Alt text: A leader joins a 30-minute video demo of Vivekium

Also the image animation that is built here like buildings, office spaces, laptops, etc  are not great they are just very basic and simple, improve them 5x great more realistic.

A product film of 60 to 90 seconds: opening section of Home. [will be added soon]

Photos of Saravan and the team: Company page.

## Brand look

Violet replaces navy, green and cream everywhere: website, login, registration, emails and share image. Use Outfit for headings and Figtree for text. Remove the serif heading font. Recolour the city drawing on the login and registration pages from green to violet tints.

| Name | Colour | Use |
| --- | --- | --- |
| Violet | #7F43EC | Buttons, links, icons, highlighted card |
| Deep violet | #5A25C4 | Button hover, “Very High” label with white text |
| Mid violet | #BFA0F7 | “High” label with ink text, borders |
| Light violet | #E6DAFF | “Medium” label with ink text, slanted shapes |
| Pale violet | #F5F0FF | Alternate section background |
| Ink | #060E36 | Headings, dark sections, footer |
| Text | #434A68 | Paragraphs |
| White | #FFFFFF | Main background; “Low” label with an ink border |
| Soft teal | #DDF5F1 with #07564F text | Only the “Confirmed” label |

Headings: page headline about 64 px on desktop and 42 px on phone. Section heading about 42 px and 31 px. Body text 18 px.

Shape: cards with 20 px corners, buttons with 12 px corners, content width 1200 px, 88 px space above and below sections.

Dark theme: background #060E36, cards #101942, headings white, text #C9CCDF, links and icons #BFA0F7.

## Navigation, footer and pages to hide

| Menu item | Address |
| --- | --- |
| Home | / |
| Why and How | /why |
| V-HINT Analysis | /report |
| Humalligence Lab | /humalligence |
| Pricing | /pricing |
| Company | /company |
| Login (right side) | keep as it is today |
| Book Demo (button) | /demo |

These six items replace the Product, Company and Start drop-down menus. On a phone, show the logo, the Book Demo button and a menu button.

Footer, Product: Why and How, V-HINT Analysis, Pricing, FAQ (/#faq).

Footer, Company: Varpitech, Humalligence Lab, Contact (/company#contact), Book Demo.

Footer, Legal: Privacy and Refund Policy, Terms.

Footer text: Acquire Human Intelligence. Autonomously. / A Varpitech Private Limited product. / © 2026 Varpitech Private Limited

Hide /insights and /clients: remove both from the menu, footer and sitemap, and redirect both to Home with a temporary redirect. Keep the code for later use.

## Home page (/)

What to do: Rewrite the page. Remove “Not another AI-powered hiring tool”, the 8-step process, the Agentic AI table (it moves to Why and How), “Human Intelligence is an organisational consideration” and the “See Vivekium in context” block. The FAQs open and close, with the first one open. Add FAQ structured data from the same text.

### Final text

#### Section 1

- Text: A new way to acquire talent
- Page headline: Acquire Human Intelligence. Autonomously.
- Text: Know them before you meet them.
- Text: Vivekium reads each candidate against what your business needs and gives you one written analysis, so you walk into the interview already knowing the person.
- Button or link: Book Demo → /demo
- Button or link: See a sample V-HINT Analysis → /report
- Text: Applied AI informs the decision. People make it.
- Image: vhint-report-short.png, or keep the live interactive sample restyled to match it

#### Section 2

- Section heading: Faster hiring is not the same as a better decision
- Text: A CV tells you what a person has done. It does not tell you whether they can deliver what this business and this role need next, whether they will join, or whether they will stay.

#### Section 3

- Section heading: How it works, in five steps
- Image: step-1-understand.png. Alt text: "A business leader looks at where the business is going"
- Number: 1
- Card or sub-heading: Understand the business
- Text: Your leaders say where the business is going and what this role must help it achieve.
- Image: step-2-agree.png. Alt text: "A function head and a hiring manager agree and lock the role"
- Number: 2
- Card or sub-heading: Agree the role
- Text: The function head and hiring manager confirm the duties and five results. The role is then locked.
- Image: step-3-talk.png. Alt text: "A candidate has a natural conversation"
- Number: 3
- Card or sub-heading: Talk to each person
- Text: One natural conversation, by voice or by typing, shaped to the role and to the person.
- Image: step-4-weigh.png. Alt text: "Evidence and open questions are weighed"
- Number: 4
- Card or sub-heading: Weigh the evidence
- Text: What the person said is read against the locked role.
- Image: step-5-read.png. Alt text: "A leader reads one clear report with the reasons"
- Number: 5
- Card or sub-heading: Read the V-HINT Analysis
- Text: One clear report, with the reasons behind every grade.
- Button or link: See Why and How → /why

#### Section 4

- Image: six-views-diagram.png. Alt text: "Six views of a person come together in one V-HINT Analysis"
- Section heading: One report. Reasons, not scores.
- Text: Job-based requirements, functional alignment, business match and performance outcomes, each graded in words. Join and Stay and background verification are in the same report.
- Button or link: See a sample V-HINT Analysis → /report

#### Section 5

- Section heading: What one managerial role can save
- Text: 13 hours
- Text: of leaders’ time
- Text: ₹9,320
- Text: after paying for the reports
- Text: Worked example, not a client result. It assumes 8 candidates, two leader-hours for each first meeting and leader time at ₹1,000 an hour. With Vivekium, it assumes 15 minutes to read each report and one hour to agree the role.

#### Section 6

- Section heading: It began with a challenge, not with a technology
- Text: Vivekium is the first product from Humalligence Lab, where every Varpitech product starts by listening to industry, business and HR leaders.
- Button or link: Visit Humalligence Lab → /humalligence

#### Section 7

- Section heading: Questions leaders ask
- FAQ question: What is Vivekium?
- Text: Vivekium helps your leaders know a candidate before they meet them. Your leaders tell us what the business needs. Each candidate then has a conversation shaped to the role and to their own experience. You receive one written analysis, called a V-HINT Analysis, for every candidate who completes it.
- FAQ question: How is it different from other AI tools?
- Text: Most AI tools start from the job description and a CV, and give you a list or a ranking. Vivekium starts from what your leaders are building toward, and gives you reasons in words.
- FAQ question: What do I get for each candidate?
- Text: One V-HINT Analysis. It reads the person on job-based requirements, functional alignment, business match and performance outcomes, and adds an overall analysis with a suggested next step. Join and Stay shows how likely the person is to join, and to stay for the years you choose. Background verification is in the same report.
- FAQ question: Will the same person get the same report everywhere?
- Text: No. Each report is made for one job in one company. It changes from company to company, and from job to job inside the same company, because the business need changes.
- FAQ question: Does the AI make the decision?
- Text: No. AI informs. People decide. The report keeps apart what the candidate said, what was confirmed and what the AI read into it, so your team can question it and decide.
- FAQ question: What does the candidate agree to?
- Text: Each candidate is told what the conversation is for and agrees before it begins. Background verification needs the candidate’s consent. So does the same employer keeping the report or the photo.
- FAQ question: Which grades does it cover?
- Text: Six: Entry Level, Junior, Managerial, Senior, Leadership and CXO. The four parameters stay the same. The conversation and the standard of evidence change with the grade. Our focus is Managerial and above.
- FAQ question: What does it cost?
- Text: You buy a fixed number of reports, from a Trial of 20 reports for ₹9,999, excluding GST. Every feature is in every plan. An unfinished assessment uses no report. Unused reports in the paid plans roll over for three months.
- FAQ question: How is candidate data protected?
- Text: Access is by role, and a V-HINT Analysis is never shown to another company. The session recording is deleted when the job closes, and the other assessment data for that job is deleted 30 days later. A report downloaded with the candidate’s consent stays with that employer.
- FAQ question: How do I start?
- Text: Book a 30-minute demo and bring one role you are filling now. Or start the Trial of 20 reports.

#### Section 8

- Section heading: Bring one role you are filling now
- Text: We will show you how Vivekium reads it.
- Button or link: Book Demo → /demo

## Why and How page (/why)

What to do: Why and How become one page. Remove the 7-step process, “Additional decision insights”, both “Human judgement remains central” sections, “What sets Vivekium apart”, “Built for organisational relevance” and the “See Vivekium in context” block. Keep the anchor #how-it-works.

### Final text

#### Section 1

- Page headline: Understand people in the context of your business
- Text: Vivekium looks at how a person, the role, the function and the direction of the business fit together. It does not stop at matching a CV to a job description.

#### Section 2

- Section heading: What changes for you
- Tab: CEO and business heads
- Tab: CHRO and HR leaders
- Tab: Hiring managers
- Tab: Recruiters
- Image: role-ceo.png. Alt text: "A chief executive with a clear view of where the business is heading"
- Card or sub-heading: Without Vivekium
- Text: You meet candidates with little more than a CV and a recruiter’s summary, and the opening interview is spent finding out who the person is.
- Card or sub-heading: With Vivekium
- Text: For a candidate who has completed the assessment, you can read a V-HINT Analysis before the meeting. You know how the candidate matches where the business is heading, what they are likely to deliver, and which questions are worth your time.

#### Section 3

- Section heading: How it works
- Number: 1
- Card or sub-heading: Understand the business
- Text: Leaders share where the business is going, what is changing and what this role must help it achieve. Everything after this is read against that need.
- Number: 2
- Card or sub-heading: Agree the role
- Text: The function head and hiring manager confirm the duties, the grade and five results the role is judged on. The role is locked, so every candidate is read against the same need.
- Number: 3
- Card or sub-heading: Talk to each person
- Text: One natural conversation, by voice or by typing, shaped to the role and to the person. Follow-up questions adapt to what they say.
- Number: 4
- Card or sub-heading: Weigh the evidence
- Text: Strengths, gaps and open points are kept apart. The report separates what the person said, what was confirmed and what the AI read into it.
- Number: 5
- Card or sub-heading: Read the V-HINT Analysis
- Text: Your leaders read one report, question it and decide.

#### Section 4

- Section heading: No two companies are the same. No two reports are the same.
- Text: A V-HINT Analysis is made for one person and one job in one company. The same person applying to another company, or to another job in your own company, gets a different analysis, because the business need is different.

#### Section 5

- Section heading: From automating activities to applying intelligence
- Text: Agentic AI describes how AI systems can act. Applied AI describes the purposeful application of AI to a real-world problem. Vivekium’s proposition is centred on the latter.

| Automation-led Agentic AI approach | Vivekium’s Applied AI approach |
| --- | --- |
| Focuses on automating activities and workflows. | Focuses on applying intelligence to organisational problems. |
| Emphasises speed, productivity and process execution. | Emphasises understanding people in the context of organisational needs. |
| Connects tasks, tools and workflows. | Connects relevant human evidence to meaningful organisational decisions. |

#### Section 6

- Section heading: Built for every grade, from Entry Level to CXO
- Text: The four parameters stay the same at every grade. What counts as strong evidence changes. A graduate is not read like a business head.

| Grade | What the role carries | What the V-HINT Analysis looks for |
| --- | --- | --- |
| Entry Level | Learning the work and delivering tasks under guidance | Foundations, ability to learn, reliability |
| Junior | Owning defined pieces of work and delivering on time | Skills in practice, quality of delivery, growth so far |
| Managerial | Delivering through a team | Execution, people leadership, results against targets |
| Senior | Owning a function’s results and decisions across teams | Depth in the function, judgement across teams, lasting improvement |
| Leadership | Setting direction and leading change across the organisation | Strategy, change delivered, influence, culture built |
| CXO | Leading the whole business with the Board | Judgement, growth, governance, fit with where the business is heading |

- Button or link: Book Demo → /demo

### Text for all four tabs

| Tab | Picture | Without Vivekium | With Vivekium |
| --- | --- | --- | --- |
| CEO and business heads | role-ceo.png | You meet candidates with little more than a CV and a recruiter’s summary, and the opening interview is spent finding out who the person is. | For a candidate who has completed the assessment, you can read a V-HINT Analysis before the meeting. You know how the candidate matches where the business is heading, what they are likely to deliver, and which questions are worth your time. |
| CHRO and HR leaders | role-chro.png | Each function fills roles its own way, evidence is scattered across emails and spreadsheets, and an appointment that goes wrong is hard to explain afterwards. | Every role is read on the same four parameters. Each completed assessment leads to its own V-HINT Analysis, with background verification in the same report. |
| Hiring managers | role-manager.png | You sit through interviews with candidates who were never right for the role, and you have to defend a choice built on impressions. | You define what the role needs once and confirm it. You then meet people with the evidence, the reasons and the open questions in front of you. |
| Recruiters | role-recruiter.png | You spend most of the week reading CVs, scheduling screening calls and chasing feedback, with little time left for the candidates who matter. | You bring your leaders one clear analysis for each person who completed the assessment, and spend your time moving the right conversations forward. |

## V-HINT Analysis page (/report)

What to do: Change the Overall Analysis from “Matching” to “High”. Use “Likely to join” and “Likely to stay for 3 years” in place of Joining Prediction and Stay Prediction. Remove “The four core parameters”, “Additional decision insights”, “Evidence and information assurance” and the old data-care section, which are replaced by the text below.

### Final text

#### Section 1

- Page headline: V-HINT Analysis
- Text: Vivekium’s Human Intelligence Analysis
- Text: One report for one person and one job. It gives your leaders the evidence, the reasons and the questions still open.
- Text: Illustrative presentation only. No real candidate information or actual assessment result.
- Image: vhint-report-full.png, or keep the live interactive sample restyled to match it

#### Section 2

- Section heading: What the report reads
- Card or sub-heading: Job-based requirements
- Text: Can this person do the work this role needs?
- Card or sub-heading: Functional alignment
- Text: Does their experience fit how this function really works?
- Card or sub-heading: Business match
- Text: Do they fit where the business is going?
- Card or sub-heading: Performance outcomes
- Text: Have they delivered the kind of results this role is judged on?
- Card or sub-heading: Overall analysis
- Text: What do the four say together, and what is the suggested next step?
- Card or sub-heading: Likely to join
- Text: What did the person tell us that helps or slows a yes?
- Card or sub-heading: Likely to stay
- Text: What could keep the person for the 2, 3 or 5 years you choose, and what could move them?
- Card or sub-heading: Background verification
- Text: Which previous employers replied, and what did they confirm?

#### Section 3

- Section heading: The candidate agrees. Your company keeps control.
- Card or sub-heading: Consent first
- Text: Each candidate is told what the conversation is for and agrees before it begins.
- Card or sub-heading: Background verification
- Text: Previous employers are contacted only with the candidate’s consent.
- Card or sub-heading: Keeping the report and photo
- Text: The same employer may keep a candidate’s V-HINT Analysis and photo only if the candidate has agreed.
- Card or sub-heading: One company, one job
- Text: A V-HINT Analysis is never shown to another company or used for another job.
- Card or sub-heading: Removed after the job closes
- Text: The session recording is deleted when the job closes. The other assessment data for that job is deleted 30 days later. A report downloaded with the candidate’s consent stays with that employer.
- Card or sub-heading: Access by role
- Text: Each person in your team sees only what their work needs.
- Card or sub-heading: People decide
- Text: Vivekium does not select or reject anyone. Your team decides.
- Text: A candidate who agreed, in their profile declaration, to be matched with other companies’ jobs can have their profile and resume considered for those jobs.
- Text: Designed around India’s Digital Personal Data Protection Act, 2023.
- Button or link: Book Demo → /demo

## Humalligence Lab page (/humalligence)

What to do: Replace the whole page. The name is always “Humalligence Lab”. Remove “People & Business Solutions Lab” across the site.

### Final text

#### Section 1

- Text: Varpitech’s product lab
- Page headline: Humalligence Lab
- Text: Every product begins with a real challenge.
- Text: Industry, business and HR leaders bring us the problems they live with. We take each one as a challenge, and design a right and genuine solution where the ones available today leave a gap.

#### Section 2

- Image: lab-scene.png. Alt text: "Leaders share real challenges, the Lab studies them, and a product takes shape"

#### Section 3

- Section heading: How the Lab works
- Number: 1
- Card or sub-heading: Interact
- Text: We meet industry, business and HR leaders and listen before we suggest anything.
- Number: 2
- Card or sub-heading: Understand
- Text: We find the real problem behind what we heard, and who it affects.
- Number: 3
- Card or sub-heading: Study the market
- Text: We look at the solutions already available, what they do well and what they leave unsolved.
- Number: 4
- Card or sub-heading: Design the product
- Text: We build only where there is a genuine need, and test it against the challenge leaders gave us.

#### Section 4

- Section heading: Vivekium, the first product from the Lab
- Card or sub-heading: The challenge
- Text: Leaders told us that people are chosen on a CV and a short meeting, without enough evidence of what the business needs.
- Card or sub-heading: What we did
- Text: Our founder held 100+ interactions with industry, business and HR leaders, and has reviewed 600+ HR products worldwide.
- Card or sub-heading: What came out
- Text: Vivekium, which gives leaders one written analysis for each person, read against their own business need.
- Text: These conversations shaped our thinking. They do not mean that any leader endorses the product.
- Button or link: See Why and How → /why

#### Section 5

- Section heading: Led by experience, open to more minds
- Text: Manjunath Sastry Madugula, Founder and CEO of Varpitech, heads Vivekium. As the Lab grows, we plan to bring in thinkers and experts from industry, business, HR and research.

#### Section 6

- Section heading: Have a challenge we should study?
- Text: Tell us about a people or business problem that today’s solutions have not solved for you.
- Button or link: Share a challenge → mailto:contact@vivekium.com

## Pricing page (/pricing)

What to do: Move the page from /investment to /pricing. Prices do not change. “Popular” becomes “Recommended”. Each button keeps its current registration link and plan.

### Final text

#### Section 1

- Page headline: Plans and Pricing
- Text: Choose a plan by the number of candidates you expect to assess. Every plan has every feature.
- Text: Prices exclude GST.

#### Section 2

- Card or sub-heading: Trial
- Text: ₹9,999
- Text: for 20 reports
- Text: Valid for 30 days, once for each company
- Button or link: Start Trial → keep the current registration link for this plan
- Card or sub-heading: Starter
- Text: ₹24,000
- Text: for 48 reports
- Text: Unused reports roll over for three months
- Button or link: Buy Now → keep the current registration link for this plan
- Label: Recommended
- Card or sub-heading: Growth
- Text: ₹52,800
- Text: for 110 reports
- Text: Unused reports roll over for three months
- Button or link: Buy Now → keep the current registration link for this plan
- Card or sub-heading: Scale
- Text: ₹1,19,600
- Text: for 260 reports
- Text: Unused reports roll over for three months
- Button or link: Buy Now → keep the current registration link for this plan
- Card or sub-heading: Pro
- Text: ₹2,42,000
- Text: for 550 reports
- Text: Unused reports roll over for three months
- Button or link: Buy Now → keep the current registration link for this plan

#### Section 3

- Section heading: How reports are used
- Card or sub-heading: One report
- Text: One candidate’s V-HINT Analysis for one job.
- Card or sub-heading: An unfinished assessment uses no report
- Text: This includes one that is never opened, is left midway, or ends early because the camera or microphone stopped.
- Card or sub-heading: When your reports are used
- Text: Renew for another month or move to a larger plan at any time.
- Card or sub-heading: No seats, and no limits
- Text: On jobs, recruiters or candidates.
- Button or link: Book Demo → /demo

## Company page (/company)

What to do: Replace the page with the text below. Remove the old “Vivekium” and “Our approach to innovation” sections, and the line about Saravan’s own startup. Do not show any personal phone number.

### Final text

#### Section 1

- Page headline: Varpitech Private Limited
- Text: Build Human Intelligence
- Text: Varpitech builds products that help organisations understand people and make better decisions about them, using Applied AI. Every product begins in Humalligence Lab with a real challenge raised by leaders. Vivekium is the first.
- Button or link: Visit Humalligence Lab → /humalligence
- Image: varpitech-family-diagram.png. Alt text: "Varpitech is the company, Humalligence Lab is its product lab, Vivekium is the first product"

#### Section 2

- Section heading: Leadership
- Image: manjunath-photo.jpg. Alt text: "Manjunath Sastry Madugula, Founder and CEO"
- Card or sub-heading: Manjunath Sastry Madugula
- Text: Founder and CEO
- Text: Manju has spent more than 25 years in HR and HR technology. He has led HR at CHRO level in organisations of 1,000 to 3,000 people, across life sciences, US healthcare, FMCG, manufacturing, IT and engineering, and HR technology. He has reviewed 600+ HR products worldwide and advised around 15 companies.
- Text: He earlier built Recruitrix.ai, a first-of-its-kind AI-driven iPaaS (integrated platform as a service) for hiring, which was successfully acquired.
- Button or link: LinkedIn → keep the current profile link
- Card or sub-heading: Saravan Kumar M K
- Text: Founding Engineer
- Text: Saravan Kumar M K is an AI and software engineer who has worked on multiple AI-driven products, taking ideas from design to working applications. At Varpitech, he builds Vivekium across its AI workflows, backend systems and user-facing platform. He brings experience in agentic AI, LLM applications, backend development, full-stack engineering and cloud deployment, with a focus on turning complex ideas into useful products.
- Button or link: LinkedIn → keep the current profile link
- Card or sub-heading: Our team
- Text: Vivekium is developed by an engineering team working across product development and technology under the direction of its founding leadership.

#### Section 3

- Section heading: What we believe
- Text: A role is not a job description. It is what this business, this function and this role need, now and in the next few years.
- Text: A CV tells you what a person has done. A V-HINT Analysis tells you how they think, how they work and what they have delivered.
- Text: Good judgement needs good evidence that a leader can read and question.
- Text: Applied AI informs the decision. People make it.

#### Section 4

- Section heading: Talk to us
- Text: Varpitech Private Limited, 13th Floor, Building No. 9, Raheja Mindspace, Madhapur, Hyderabad, Telangana 500081
- Text: contact@vivekium.com
- Text: +91 81219 99603
- Button or link: Book Demo → /demo
- LinkedIn, Manjunath: https://www.linkedin.com/in/manjuchro
- LinkedIn, Saravan: https://www.linkedin.com/in/saravankumarmk

## Book Demo page (/demo)

What to do: Keep the existing calendar and change the slot to 30 minutes. If the calendar tool cannot take these form fields, set them up as its booking questions. Remove “You can also book on Cal.com” only if the calendar on the page works. Block public holidays.

### Final text

#### Section 1

- Page headline: See Vivekium with a role of your own
- Text: Bring one role you are filling now. In 30 minutes we will show how Vivekium reads it, and what your leaders would receive.
- Card or sub-heading: What you can discuss
- List item: A product demonstration
- List item: Your own use case
- List item: A small pilot
- Image: demo-call.png. Alt text: "A leader joins a 30-minute video demo of Vivekium"
- Card or sub-heading: Request a demo
- Form field: Name
- Form field: Company
- Form field: Designation
- Form field: Work email
- Form field: Number of roles in a year
- Text: Then choose a date and a 30-minute slot. Times are in IST.
- Button or link: Choose a time → open the existing calendar

## Phone view

On a phone, every group of cards becomes one column and wide tables scroll inside their own box. This is the top of Home at 390 px wide.

## Privacy and Terms

Make only these changes, in a separate commit, so that the company’s lawyer can review them. Do not change any other legal wording.

| Place | Change |
| --- | --- |
| Privacy, section 12 | Replace “Grievance Officer: Manjunath Madugula” with “Grievance Officer, Varpitech Private Limited”. Keep the same email, address and telephone. |
| Privacy, section 7 | Add: “The same employer may keep a candidate’s V-HINT Analysis and photo only where the candidate has agreed.” |
| Terms, section 6 | Replace “If an assessment ends early because the camera or microphone was lost, a V-HINT Analysis may be prepared from the answers already given.” with: “If an assessment ends before it is completed, for any reason, including loss of the camera or microphone, it is treated as unfinished and uses no report from the client organisation’s plan.” |
| Terms, section 10 | Add after the sentence on unfinished assessments: “This includes an assessment that ends early because the camera or microphone stopped.” |
| Both pages | Update the effective date to the day the change goes live. |

## Technical changes

- Page not found: an unknown address must show a page-not-found page with status 404. Today it opens Login. Keep private areas protected.
- Text for that page: heading “We could not find that page”, text “It may have moved. These links will help.”, buttons Home and Contact.
- Permanent redirects: /investment to /pricing, /contact to /company#contact, /faq to /#faq.
- Registration page: change “after the first monthly payment” to “after your first payment”, and mark the required fields.
- Tagline: write “Acquire Human Intelligence. Autonomously.” in the same way everywhere.
- Report use: check in the code that an assessment that is unopened, left midway or ended by a camera or microphone failure does not deduct a report. If it does, show Saravan the proposed fix before changing it.
- Six grades: check that the product uses Entry Level, Junior, Managerial, Senior, Leadership, CXO in this order. If it does not, report it to Saravan. Do not change stored data.
- Search files: update the sitemap, robots file, canonical addresses, structured data and share image.

| Page | Title | Description |
| --- | --- | --- |
| Home | Vivekium: Acquire Human Intelligence. Autonomously. | Know each candidate before you meet them. One written analysis, read against what your business needs. |
| Why and How | Why and How Vivekium Works | How Vivekium goes from your business need to a confident decision, in five steps. |
| V-HINT Analysis | V-HINT Analysis: Sample Report | See how one report shows the evidence, the reasons and the open questions for one job. |
| Humalligence Lab | Humalligence Lab by Varpitech | Where every Varpitech product begins, with real challenges from industry, business and HR leaders. |
| Pricing | Vivekium Plans and Pricing | Plans from 20 to 550 reports. Every feature in every plan. |
| Company | Varpitech: The Company Behind Vivekium | Meet the team behind Vivekium and Humalligence Lab. |
| Book Demo | Book a Vivekium Demo | Bring one role and see how Vivekium reads it, in 30 minutes. |

## Final checklist

- Every page matches its target picture on a laptop, and works at 375 px without sideways scrolling.
- Light and dark themes are readable on every page.
- No green, cream or serif heading remains on the website, login, registration page or emails.
- Search the public pages for these words. None should remain: Matching, Joining Prediction, Stay Prediction, People & Business Solutions Lab, Popular, first monthly payment, Not another AI-powered.
- Every button, redirect, LinkedIn link and plan link opens the right page.
- The sample report, tabs and FAQs work with keyboard and touch.
- An unknown address shows the page-not-found page, and login still works.
- The build and existing tests pass, and Saravan has seen the preview before anything goes live.
