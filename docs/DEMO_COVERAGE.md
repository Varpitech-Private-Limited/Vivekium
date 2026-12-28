# Demo coverage

**Status:** current. **Updated:** 2026-12-28 (register W-85, W-99, W-106; Final Build Document sections 2, 3, 5, 7 and 9). The demo sits the AI interview in a text chat, with no microphone in the demo. There is no fixed number of questions (`lib/demo-sim/interview.ts`): each need of the job (every Skill, Leadership, Execution and Influence, the four business areas, each agreed result) is asked once, Must-haves first; a need answered only partly after its follow-up gets one more question; the interview ends when every need is covered or at 90 minutes. The progress reads "Must-have needs: 3 of 5 covered". Agreed results are never quoted to the candidate. On a job on hold, closed or past its 30 days a candidate who has not started cannot start, and no new invitation is sent, with the server's sentences. A candidate is never stopped for credits: a finished report that finds none waits, reading "Assessment completed. Buy a plan to receive the report.", and is given out when a plan is bought. Reports are served and printed in the 5.0 shape, read from the sample people's record (`lib/demo-sim/analysis.ts`).

`demo.vivekium.com` is the product itself with invented data. It runs the same pages, shell and components as `app.vivekium.com`; on the demo host every API call is answered in the browser from sample data. One thing leaves the browser: when a visitor adds a public GitHub link, the browser asks GitHub for that repository, by its address alone. How it works and how to answer a new API call: [frontend/lib/demo-backend/README.md](../frontend/lib/demo-backend/README.md). The sample data and its actions: [frontend/lib/demo-sim/README.md](../frontend/lib/demo-sim/README.md).

## What keeps the demo equal to the product

| Check | What it proves |
|---|---|
| `frontend/lib/demo-backend/coverage.test.ts` | Every API call the company, candidate and public pages can make, by method and path, has a demo route. A new call fails CI until the demo answers it |
| `frontend/scripts/demo-walk.mjs` (`npm run qa:demo`) | In a real browser, as every sample person: every page opens and every control can be pressed, and two whole AI interviews (Entry Level and CXO, each asking every need once) are taken from the invitation to the PDF, one short answer earning its follow-up, with no error, no failed or outside request, no empty page, no sideways scroll at 1440 or 360 px, and no word or number the demo may not show. CI runs it in parallel parts (job `demo-walk`) |
| `frontend/lib/demo-backend/handlers/candidate-interview.test.ts` | The demo's interview runs as the design says: progress by needs covered and no number of questions told to the candidate, one follow-up under 15 words and never two, one redirect, a warning for abuse and injection, the clock that waits once for a question, and no paper, recording or withdraw route |
| `frontend/lib/demo-backend/handlers/jobs.test.ts` | A job's 30 days as the product counts them: on hold, remove the hold or the close with the days left ("N days left for this job"), after the 30 days only Activate as new job (a linked draft carrying the candidates); extra time recorded as minutes only, shown as "Extra time given"; the level suggested from the title, duties and reporting line by the server's fixed rules (`lib/demo-sim/level.ts`). Publishing waits until the company confirms the five agreed results, and the lock until the grade meanings are agreed |
| `frontend/lib/demo-backend/content/content.test.ts` | The sample reports cover every sample candidate, all job levels and all overall grades, drop no skill of the job, and hold a missing Must-have against the overall grade. One of them, Suraj Example's, is an older report with its recorded findings (`demo-sim/earlier-report.test.ts`) |
| `frontend/lib/demo-backend/demo-scope.test.tsx` | Nothing in the demo belongs to Vivekium's own staff: no provider, staff or Business Development page, person or text |
| `frontend/lib/demo-backend/project-files.test.ts`, `backend/tests/test_demo_project_tables.py` | The demo reads the files of a project as the product does: the same formats, limits, findings and record, held to what the backend's own readers find in the same files |
| `frontend/proxy.demo.test.ts` | The demo host serves the product's pages, sends sign-in to the hub, and has no API |

A page added to the product appears in the demo with no demo work. An address the product does not have is a 404 in the demo too, with `[demo] no route: METHOD path` on the console, which fails the walk.

## A visitor's own files

A file a visitor uploads is held in that tab's memory and nowhere else, and is never sent. It goes when the tab closes or reloads, when it is removed or replaced, when the account is deleted and on Reset; a resume goes as soon as it is read, and a project ZIP as soon as its record is saved. A ZIP that could not be read is kept for a retry until then. A resume (PDF or Word) is read in the browser, with no model: its headings and dates fill what the product's autofill fills, a file that does not open gets the product's sentence, and a databank person is named by their own resume. A scanned page gives no text. After a reload the page shows the file as not added and asks for it again. What a visitor types is saved in the browser until Reset.

## A project a visitor adds

A ZIP is opened and read in the tab, and a public GitHub repository is read from GitHub at one exact commit, under the product's limits and with its states, refusals and sentences. GitHub allows an address about sixty questions an hour and one reading asks three; past that, or when it does not answer, the project says it could not be reached and can be tried again. The summary, what the files support, the assessment and the interview points are composed from the record that was read (`project-summary.ts`): each names a file, a technology or a name that was found, or says what was looked for and not found. Three things differ from the product. No model runs, so the candidate's own claims are not weighed one by one. A PDF gives its text page by page, but a page packed in a way the reader does not know gives none, and the record says so. Hidden text is found in characters and in Word files, not by its colour or size, nor when a PDF never draws it. The projects of the sample people are prepared.

## What the demo adds

| Path | What it is |
|---|---|
| `/` | The hub: choose a portal and a sample person, then land where that person lands in the product |
| `/demo-sim/emails` | Every email the product would have sent, since the demo sends none |
| The strip at the bottom of each page | Says the data is invented, who you are viewing as, and offers Switch person and Reset |

Sign-in pages (`/login`, `/company/login`) open the hub. Registration, a forgotten password and Change password work without Firebase or email: a random security code is written to the demo's mailbox (Emails in the strip, which opens in its own tab) and follows the product's rules (`lib/demo-backend/security-codes.ts`): ten minutes, five tries, one a minute, used once. An address that already has an account is told so by email and gets no code.

## Sample people

Five candidates: John Doe, who has an application at every stage, and Isha, Riya, Devika and Neha Example, who have other interviews to take. Fifteen people at Northwind cover the company roles, from the Company Owner to BGV / Compliance. Asha Sample, Northwind's owner, is also Company Admin at a second company, Bluefinch, so the company switcher can be tried. The lists are `personas` in `frontend/lib/demo-sim/seed.ts` and `WORKSPACE_PERSONAS` in `seed-workspace.ts`. There is no provider, staff or Business Development person (W-99). A visitor's interview is written by `frontend/lib/demo-sim/interview.ts` from the job's level and Skills and the candidate's resume. The sample reports are in `frontend/lib/demo-backend/content/reports/`, over the papers in `content/question-sets/`; between them they cover every job level and every overall phrase. Two candidates of the Backend job are held for integrity review: Manav, whose report is shared, and Harsh, who withdrew that consent.

## Laptop

Run the frontend and open `http://demo.localhost:3000`.
