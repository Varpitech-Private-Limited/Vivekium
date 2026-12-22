# Demo backend

`demo.vivekium.com` runs the product itself: the same pages, shell and components as `app.vivekium.com`. The only difference is where API calls go. On the demo host, `install.ts` wraps `window.fetch`, and every request to `/api/...` is answered in the browser by the routes in `handlers/`, from the sample data in `lib/demo-sim` (saved in `localStorage`). Nothing leaves the browser; the demo host's content security policy refuses other origins.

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
| `blobs.ts` | Stand-in object storage for uploads (`blobUrl(key)`) |
| `handlers/*.ts` | Routes by product area |
| `content/` | The written V-HINT Analyses of the sample candidates |
| `endpoints.mjs` | Lists every API path the company, candidate and public pages call |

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
- An unanswered call returns 501 and logs `[demo] not simulated: METHOD path`; the page shows its own error state.
- `handlers/intelligence-dictionary.ts` is generated from the backend's Intelligence Dashboard tables. After a change to a measure, a configuration kind or an expense field, run `backend/.venv/Scripts/python frontend/scripts/gen-demo-intelligence-dictionary.py` from the repository root.
