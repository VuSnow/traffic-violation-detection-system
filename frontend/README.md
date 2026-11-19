# Review web app

The web interface of the violation review system: Part 9 of `docs/superpowers/specs/2026-11-19-review-app-design.md`.
It speaks the API written in `review/contract/openapi.yaml`.

**Two modes.** In live mode every page speaks to the review API (Parts 6 to 8 have every operation of the contract).
The static mode keeps an in-memory API (`src/api/fixture/`) with fictitious people, plates and cases, and a synthetic
clip: the tests use it, and it shows the interface without a server.

## Run it

Node 24.

```bash
npm ci
npm run dev        # http://localhost:5173
```

Log in as `truongphong` / `demo` (the authority: reviews cases and issues decisions) or `canbo` / `demo` (an officer:
views only).

**Live mode**, with the review API: start the API on the server (Task 11 of the Part 6 plan), open a tunnel, then run

```bash
ssh -N -L 8051:127.0.0.1:8051 20.0.14.182    # in another terminal
npm run dev:live                              # Vite proxies /api to 127.0.0.1:8051 (REVIEW_API_PROXY to change it)
```

and log in with an account of the API's database.

## Test it

```bash
npm test           # Vitest, Testing Library, and Mock Service Worker for the HTTP client
npm run typecheck
npm run build      # into dist/
```

Following the project's rule, the tests run on ai_server_2: copy `frontend/` there (without `node_modules/` and
`dist/`) and run them with Node 24 from the conda environment `~/workspace/dungvu/envs/web` (the server's own Node is
12).

## Layout

| Path | Holds |
|---|---|
| `src/api/schema.ts` | Types generated from the contract: `npm run contract:types` after the contract changes |
| `src/api/ReviewApi.ts` | The interface the pages use: one method per operation of the contract |
| `src/api/fixture/` | The in-memory implementation and its data |
| `src/api/http/` | The HTTP implementation, used in live mode, and the tests of the app on it |
| `src/auth/` | The session, and the routes kept for a logged-in account or a role |
| `src/layout/` | The sidebar and its menu by role |
| `src/pages/` | One file per screen; `pages/case/` holds the parts of the review page |
| `src/components/` | Pieces shared by pages: tables, tags, plates, the dashboard's figures |
| `src/lib/` | Plates, dates in +07:00, money, Vietnamese labels, error messages |
| `test/` | Test setup and `renderApp`, which renders the whole app at a route, logged in or not |

## When the contract changes

Run `npm run contract:types`, then follow the type errors: the operation goes in `ReviewApi`, in
`src/api/http/createHttpApi.ts` (its path must be one of the contract's) with a Mock Service Worker test (`test/msw.ts`),
and in the fixture.
