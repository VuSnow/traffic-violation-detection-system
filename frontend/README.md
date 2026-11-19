# Review web app

The web interface of the violation review system: Part 9 of `docs/superpowers/specs/2026-11-19-review-app-design.md`.
It speaks the API written in `review/contract/openapi.yaml`.

**Current stage.** Every page works against an in-memory API (`src/api/fixture/`) with fictitious people, plates and
cases, and a synthetic clip. In live mode, the operations the review API already has go to it instead: login, logout
and the account (Part 6), the cameras, the segments, their videos and the upload of the simulator page (Part 7). The
cases, the register and the decisions follow with Part 8; until then, a real segment's cases link to the fixture's.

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

and log in with an account of the API's database. The pages it does not have yet keep the fixture's data, shown for
an account of the same role.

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
| `src/api/http/` | The HTTP implementation, of the routes the review API has |
| `src/api/createLiveApi.ts` | Live mode: the HTTP routes where they exist, the fixture elsewhere |
| `src/auth/` | The session, and the routes kept for a logged-in account or a role |
| `src/layout/` | The sidebar and its menu by role |
| `src/pages/` | One file per screen; `pages/case/` holds the parts of the review page |
| `src/components/` | Pieces shared by pages: tables, tags, plates, the dashboard's figures |
| `src/lib/` | Plates, dates in +07:00, money, Vietnamese labels, error messages |
| `test/` | Test setup and `renderApp`, which renders the whole app at a route, logged in or not |

## Adding a route of the real API

Add the operation to `HttpApi` in `src/api/http/createHttpApi.ts` (its path must be one of the contract's), test it
with Mock Service Worker (`test/msw.ts`) against an answer shaped as the contract says, and take it from the HTTP side
in `createLiveApi`. Once every route is there, live mode becomes the only mode. The pages do not change.
