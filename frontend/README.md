# Review web app

The web interface of the violation review system: Part 9 of `docs/superpowers/specs/2026-11-19-review-app-design.md`.
It speaks the API written in `review/contract/openapi.yaml`.

**Current stage: a static interface.** Every page works, but against an in-memory API (`src/api/fixture/`) with
fictitious people, plates and cases, and a synthetic clip. Nothing is sent to a server, and a reload starts the data
again. The HTTP implementation comes once the review API (Parts 6 to 8) exists.

## Run it

Node 24.

```bash
npm ci
npm run dev        # http://localhost:5173
```

Log in as `truongphong` / `demo` (the authority: reviews cases and issues decisions) or `canbo` / `demo` (an officer:
views only).

## Test it

```bash
npm test           # Vitest and Testing Library, 96 tests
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
| `src/auth/` | The session, and the routes kept for a logged-in account or a role |
| `src/layout/` | The sidebar and its menu by role |
| `src/pages/` | One file per screen; `pages/case/` holds the parts of the review page |
| `src/components/` | Pieces shared by pages: tables, tags, plates, the dashboard's figures |
| `src/lib/` | Plates, dates in +07:00, money, Vietnamese labels, error messages |
| `test/` | Test setup and `renderApp`, which renders the whole app at a route, logged in or not |

## Switching to the real API

Write an HTTP implementation of `ReviewApi` in `src/api/` (cookie session, `fetch` with `credentials: 'same-origin'`,
an `ApiError` with the status for any answer other than success), test it against mocked answers of the contract, and
pass it to `<App>` in `src/main.tsx` instead of the fixture. The pages do not change.
