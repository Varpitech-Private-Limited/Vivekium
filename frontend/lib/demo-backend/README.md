# Demo backend

`demo.vivekium.com` runs the product itself: the same pages, shell and components as `app.vivekium.com`. The only difference is where API calls go. On the demo host, `install.ts` wraps `window.fetch`, and every request to `/api/...` is answered in the browser by the routes in `handlers/`, from the sample data in `lib/demo-sim` (saved in `localStorage`). One thing leaves the browser: when a visitor adds a public GitHub link as a project, `github.ts` asks `api.github.com` and `raw.githubusercontent.com` for that repository, and the request holds its address and nothing about the visitor. The demo host's content security policy refuses every other origin.

So a change to a product page appears in the demo with no demo work. A new API call needs a demo route; `coverage.test.ts` fails until it has one. The demo holds the company and candidate workspaces only, so a call made nowhere but in the staff areas needs none (`endpoints.mjs` works that out from the imports).

On a laptop, open `http://demo.localhost:3000` (any browser resolves `*.localhost` to this machine).

## Pieces

| File | What it does |
|---|---|
| `runtime.ts` | `isDemoRuntime()`: true on `demo.vivekium.com` and `demo.localhost` |
| `install.ts` | Wraps `fetch` on the demo host (called from `components/session-provider.tsx`) |
| `backend.ts` | Turns a `Request` into a `Response` through the route table; latency 150 to 400 ms |
| `router.ts` | `route(method, pattern, handler)`, `reply`, `file`, `refuse` |
| `session.ts` | Who is signed in (chosen on the hub at `/`), and the `/auth/me` answer |
| `blobs.ts` | Uploads, in this tab's memory only: a visitor's file may be real. A file goes when the demo's data stops naming it, when the account is deleted and on Reset; call `removeBlob(key)` once a file that the data never names has been read. After a reload it is gone, so a route treats a missing file as one never added |
| `links.ts` | Answers a plain link or an image whose address is an API route |
| `project-reading.ts` | A candidate's projects: the states, the retry, the hiring team's view, the prepared projects of the sample people. `project-files.ts` holds the readers, `project-archive.ts` the ZIP rules, `github.ts` the repository, `project-record.ts` the record, `project-summary.ts` what is written from it and `project-skills.ts` what a project shows for a skill |
| `pdf/` | The V-HINT Analysis and the GST invoice, drawn in the browser |
| `handlers/*.ts` | Routes by product area |
| `handlers/candidate-interview.ts` | The AI interview (`docs/architecture/AI_INTERVIEW_DESIGN.md` section 5): readiness, start, respond, draft and the monitoring. The demo offers no microphone (`voice_input_available` is false), so the page hides the mic and the voice stream route refuses; speaking an answer is checked only in the product |
| `content/` | The written V-HINT Analyses of the sample candidates |
| `endpoints.mjs` | Lists every API call (method and path) the company, candidate and public pages make, read from the syntax tree. `node lib/demo-backend/endpoints.mjs` prints it |

## Writing a route

```ts
import { getState, update } from "@/lib/demo-sim/store";
import { refuse, reply, route } from "../router";
import { requireSession } from "./auth";

route("GET", "/jobs/:id", ({ params }) => {
  requireSession();
  const job = getState().jobs.find((item) => item.id === params.id);
  if (!job) throw refuse(404, "Not found");
  return toJobResponse(job); // the exact shape the backend returns
});

route("POST", "/jobs/:id/publish", ({ params, body }) => {
  update((draft) => publishJob(draft, me, params.id)); // reuse lib/demo-sim actions
  return reply(204);
});
```

- Return the exact response shape of the real endpoint. Read the backend route and its Pydantic schema (`backend/app/api/`, `backend/app/schemas/`) and the frontend type the page uses.
- Change data with `update(...)` from `lib/demo-sim/store`, reusing the action functions in `lib/demo-sim` (`moveStage`, `publishJob`, `inviteStaff`...). A refusal the server would make is `throw refuse(status, "sentence")`.
- `query` holds the search parameters, `body` the JSON body, `form` a multipart body.
- Permissions: refuse with 403 where the server would; `holds(member, capability)` answers for company staff.
- Rules of the product still hold: no number beside an assessment reaches a page, no em dash, grades are words.
- An address with no route is a 404, as in the product, and logs `[demo] no route: METHOD path`.
- `npm run qa:demo -- http://demo.localhost:3000 <folder>` walks every page and control as every sample person (`scripts/demo-walk.mjs`).
- `project-tables.json` and `project-reading.golden.json` are generated from the backend's project readers, so that the demo reads a file as the product does. After a change in `backend/app/services/projects/`, run `backend/.venv/Scripts/python frontend/scripts/gen-demo-project-tables.py` from the repository root; `backend/tests/test_demo_project_tables.py` fails until you do, and `project-files.test.ts` fails where the demo's reader then differs.
- `handlers/intelligence-dictionary.ts` is generated from the backend's Intelligence Dashboard tables. After a change to a measure, a configuration kind or an expense field, run `backend/.venv/Scripts/python frontend/scripts/gen-demo-intelligence-dictionary.py` from the repository root.
