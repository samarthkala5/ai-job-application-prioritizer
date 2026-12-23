# Build plan

Based on [USE_CASE_DECISIONS.md](USE_CASE_DECISIONS.md).

## Build

| Item | Lives in | Notes |
|---|---|---|
| HTTP adapter (FastAPI) | `api/` | calls existing Python functions; binds to 127.0.0.1 |
| API dependencies | `requirements-api.txt` | root `requirements.txt` is not touched |
| Shared types | `packages/shared-types` | types only |
| BFF (Node, TypeScript, Express) | `services/bff` | proxy, validation, size limits, health, static files |
| Web app (Vite, React, TypeScript) | `frontend-react` | upload and confirm, ranked jobs, why panel, history, tracker and CSV, offline badge |
| Linux target | `Dockerfile`, `Makefile`, `scripts/linux/run.sh`, `.github/workflows/ci.yml` | Streamlit stays the default image |

## Not building

| Item | Decision | Reason |
|---|---|---|
| Electron, Swift, Kotlin | REJECT | no user need, see the decisions file |
| Accounts, database, auto-apply, LLM tailoring, scraping | REJECT | break the privacy, determinism or terms position |
| Alerts, new job sources, ESCO, localStorage tracker | DEFER | need storage, new labels or an owner decision |
| Landing page, FAQ, category explorer and keyword search in React | DEFER | marketing and browsing pages; Streamlit keeps them |

## Feature flags

| Variable | Values | Default | Effect |
|---|---|---|---|
| `UI` | `streamlit`, `react` | `streamlit` | which UI `scripts/linux/run.sh` and `make run` start |
| `PRIORITIZER_FEED` | `snapshot`, unset | unset | use the saved snapshot, no job board calls (existing flag) |
| `PRIORITIZER_FEED_TTL` | seconds | 21600 | how long the API keeps a live feed (Remotive advises at most 4 fetches a day) |

## Rollback

The migration only adds folders. To roll back, run with `UI=streamlit` (the
default) or delete `api/`, `frontend-react/`, `services/`, `packages/`,
`requirements-api.txt` and the Node files. Streamlit Community Cloud reads
`frontend/app.py` and `requirements.txt`, which the migration does not change.

## Tests

- pytest for the adapter, including parity with the CLI and with the Streamlit
  wizard driven by `streamlit.testing.v1.AppTest`.
- vitest and supertest for the BFF.
- React Testing Library for screens.
- Playwright end to end: React, BFF and Python together, offline.
- A contract test for the TypeScript types.

## Metrics to check after each stage

- pytest count and result, ruff result.
- `experiments/pooled_eval.py` output unchanged.
- CLI order, tiers and scores equal to the baseline golden file.
- Ranking time through the API, warm model.
