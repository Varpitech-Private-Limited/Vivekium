# Demo coverage

**Status:** current. **Updated:** 2026-12-22 (register W-85, W-86).

`demo.vivekium.com` is the product itself with invented data. It runs the same pages, shell and components as `app.vivekium.com`; on the demo host every API call is answered in the browser from sample data, and nothing leaves the browser. How it works and how to answer a new API call: [frontend/lib/demo-backend/README.md](../frontend/lib/demo-backend/README.md). The sample data and its actions: [frontend/lib/demo-sim/README.md](../frontend/lib/demo-sim/README.md).

## What keeps the demo equal to the product

| Check | What it proves |
|---|---|
| `frontend/lib/demo-backend/coverage.test.ts` | Every API path the product's code calls has a demo route. A new call fails CI until the demo answers it |
| `frontend/lib/demo-backend/content/content.test.ts` | Every sample V-HINT Analysis has the spec's full structure (every sub-parameter, five outcomes, Join and Stay), at least 675 words in each section, 200 in each sub-parameter, 120 in each outcome, and a questionnaire of at least eight questions per parameter, in words only |
| `frontend/proxy.demo.test.ts` | The demo host serves the product's pages, sends sign-in to the hub, and has no API |

A page added to the product appears in the demo with no demo work. A call the demo does not answer returns 501 and logs `[demo] not simulated: METHOD path`; the page shows its own error state.

## What the demo adds

| Path | What it is |
|---|---|
| `/` | The hub: choose a portal and a sample person, then land where that person lands in the product |
| `/demo-sim/emails` | Every email the product would have sent, since the demo sends none |
| The strip at the bottom of each page | Says the data is invented, who you are viewing as, and offers Switch person and Reset |

Sign-in pages (`/login`, `/company/login`) open the hub. Registration pages work without Firebase or email: the security code is shown as a sample.

## Sample people

Candidate John Doe; Northwind staff in every company role (Company Owner, Company Admin, HR Head, Functional Head, Hiring Manager, Recruiter, Interviewer); Business Development; the Provider. Eight finished V-HINT Analyses follow the V-HINT Analysis Developer Specification and cover every job level and overall phrase: Anaya Example (Entry Level, Matching), Meena Example (Junior, Highly Matching), Omar Example (Junior, Partly Matching), Jane Roe (Managerial, Matching), John Doe (Managerial, Partly Matching), Kiran Example (Managerial, Not Matching), Farhan Example (Leadership, Highly Matching), Radhika Example (CXO, Partly Matching).

## Laptop

Run the frontend and open `http://demo.localhost:3000`.
