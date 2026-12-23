# Migration architecture

## Current

One Python process. Streamlit renders the pages and calls the core directly.
The CLI calls the same core. See [BASELINE.md](BASELINE.md).

## Target

```mermaid
flowchart LR
  browser["Browser"]
  subgraph react["UI=react"]
    web["frontend-react<br/>built files"]
    bff["services/bff<br/>Node, Express :4100"]
    api["api/<br/>FastAPI 127.0.0.1:4101"]
  end
  st["frontend/ Streamlit :8501<br/>UI=streamlit, default"]
  core["Python core<br/>jobfeed/ + backend/"]
  cli["scripts/prioritize.py"]
  agensi["agensi/ packages"]

  browser --> bff
  bff --> web
  bff -->|"/api/*"| api
  api --> core
  browser --> st
  st --> core
  cli --> core
  agensi -. "parity tests" .- cli
```

`packages/shared-types` is imported by the BFF and the web app at build time.

## Rules

- Python is the only place that screens, scores, tiers, sorts or counts.
- The BFF checks requests and forwards them. It never reads a job score.
- The browser shows what the API returns, in the order returned.
- The resume is sent with each ranking request and is not stored by either
  server. File names are not sent, only the file type.

## API

| Method and path | Calls | Returns |
|---|---|---|
| `GET /api/health` | feed state only | `status`, `offline` |
| `GET /api/meta` | feed, `categorize`, skill ontology | feed source, date, warning, lanes, skills, sample resumes |
| `POST /api/resume/parse?type=pdf\|docx\|txt` | `parse_pdf`, `parse_docx` | resume text |
| `POST /api/profile` | `extract_skills`, `suggest_categories`, title and years | what the ranker read |
| `POST /api/rank` | `run_funnel`, `rank_by_meaning`, `skill_payoff`, `time_saved` | shortlist |
| `POST /api/rank/cli` | `scripts/prioritize.py` `prioritize` | the CLI's JSON report |
| `POST /api/shortlist.csv` | `build_csv` | CSV |
| `POST /api/tracker/metrics` | `tracker_metrics` | counts |
| `POST /api/tracker.csv` | `tracker_csv` | CSV |
| `POST /api/tracker/import` | `tracker_from_csv` | rows |

## Use cases

Valid: React UI for the ranking flow, HTTP adapter, shared types, BFF (weak,
see the decisions), Linux container and CI.

Rejected: Electron, Swift, Kotlin, accounts, database, auto-apply, LLM
tailoring in the app, scraping.

## Phases

1. Shared types, API adapter and BFF.
2. React app, offline.
3. Docker, Makefile, run script, CI.
4. Parity and contract tests.
5. README and figures.

## Flags and rollback

`UI`, `PRIORITIZER_FEED`, `PRIORITIZER_FEED_TTL`; see
[BUILD_PLAN.md](../research/BUILD_PLAN.md). Streamlit stays the default until
the owners accept the parity results. Nothing in `frontend/`, `backend/`,
`jobfeed/` or `requirements.txt` changes.

## Parity tests

| Test | Compares |
|---|---|
| CLI path | `prioritize()` in Python against `POST /api/rank/cli` |
| UI path | the Streamlit wizard's session shortlist against `POST /api/rank` |
| Full stack | API answer against what React renders, through the BFF |

## Metrics to verify after each integration

Test counts, ruff, evaluation output, golden CLI order, and ranking time through
the API.
