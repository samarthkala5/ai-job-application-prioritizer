# AI Job Application Prioritizer

[![Live demo](https://img.shields.io/badge/live%20demo-job--application--prioritizer.streamlit.app-145A41?logo=streamlit&logoColor=white)](https://job-application-prioritizer.streamlit.app)
[![CI](https://github.com/samarthkala5/ai-job-application-prioritizer/actions/workflows/ci.yml/badge.svg)](https://github.com/samarthkala5/ai-job-application-prioritizer/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![SBERT](https://img.shields.io/badge/model-all--MiniLM--L6--v2-555)
![Ruff](https://img.shields.io/badge/lint-ruff-D7FF64)
![No API keys](https://img.shields.io/badge/API%20keys-none-145A41)

**Upload your resume once. Get today's remote jobs ranked into three tiers: apply now, learn one skill first, or leave for later.**

**Try it now: [job-application-prioritizer.streamlit.app](https://job-application-prioritizer.streamlit.app)** (no sign-up). Or jump straight to a ranked example: [ML engineer](https://job-application-prioritizer.streamlit.app/?demo=ml) · [data analyst](https://job-application-prioritizer.streamlit.app/?demo=data) · [embedded](https://job-application-prioritizer.streamlit.app/?demo=embedded).

You can also run it on your own machine. There's no account, no API key, and no LLM call anywhere in the ranking. The same resume and the same job feed always give the same ranking, and every rank shows its reasons: skills you have, skills you're missing, and the four numbers behind the score.

Built as a B.Tech project at SVNIT Surat (Department of Electronics and Communication Engineering).

There are two UIs over one Python core. **Streamlit** is the default and is what the live demo runs. A **React and TypeScript** UI covers the ranking flow and runs locally only.

![The dashboard: ranked jobs, tier split, skills with the biggest payoff and a plan for the week](docs/screenshots/ui_dashboard.png)

---

## What it does

- **Pulls live remote listings** from three public job boards (Arbeitnow, Remotive, Jobicy). The Streamlit app refreshes them every 15 minutes and the React UI's API every 6 hours. A saved snapshot covers the times the boards are down.
- **Reads your resume** (PDF, DOCX or pasted text): your title, years of experience, and skills from a 100-skill ontology. You confirm or fix all of it before anything is ranked.
- **Screens out noise**: senior-only posts, non-English posts, non-technical titles and posts that name fewer than two specific skills.
- **Ranks and tiers** up to 12 jobs, then shows effort vs. chance for every missing skill (rough weeks to learn it, how often jobs ask for it, and a verdict).
- **Turns gaps into actions**: every missing skill links to a search for a fast way to learn it, and the dashboard names the one skill that moves the most jobs up a tier.
- **Keeps a session history** of your last three analyses (top three jobs each), so you can reopen one without uploading again.
- **Tracks applications** with statuses, follow-up dates and notes, plus CSV export and import.

| Every rank explains itself | Reopen past results without uploading again |
|---|---|
| ![Matched and missing skills, effort vs. chance and the score breakdown for one job](docs/screenshots/ui_why_panel.png) | ![Recent analyses: the top three jobs from each earlier run](docs/screenshots/ui_history.png) |

## How it works

```mermaid
flowchart LR
  classDef src fill:#e8f0fe,stroke:#2457C5,color:#18233A
  classDef cv fill:#fff4d6,stroke:#C98512,color:#18233A
  classDef core fill:#e6f4ea,stroke:#1E7A4C,color:#18233A
  classDef out fill:#fde8e4,stroke:#D23F2A,color:#18233A

  J["3 public job boards<br/>Arbeitnow · Remotive · Jobicy"]:::src --> D["TF-IDF dedupe<br/>cosine > 0.90 = same job"]:::src
  D --> C["33 job lanes<br/>categories.py"]:::src
  R["Resume<br/>PDF · DOCX · text"]:::cv --> P["Profile<br/>title · years · skills"]:::cv
  C --> Q["TF-IDF recall<br/>top 100 closest listings"]:::core
  P --> Q
  Q --> S["Screening<br/>seniority · language · skills ≥ 2"]:::core
  S --> E["SBERT meaning<br/>all-MiniLM-L6-v2, chunked"]:::core
  S --> K["Skill overlap<br/>100-skill ontology"]:::core
  E --> H["Fused score<br/>0.40 skills + 0.30 meaning<br/>+ 0.20 experience + 0.10 title"]:::core
  K --> H
  H --> T["3 tiers + effort vs. chance<br/>+ learning links"]:::out
```

1. **Dedupe and recall (TF-IDF).** The same job is often posted on two boards. TF-IDF cosine similarity above 0.90 marks a duplicate, and the extra copy is dropped. A second TF-IDF pass then keeps the 100 listings closest to the resume, so the slower model only reads likely matches.
2. **Screening.** Senior-only posts, non-English posts, non-technical titles and posts that name fewer than two specific skills are removed.
3. **Meaning (SBERT).** Resume and job description are embedded with `all-MiniLM-L6-v2` (384 dimensions). Long texts are chunked and averaged, then compared by cosine similarity.
4. **Skills.** Both sides are matched against a 100-skill ontology (with aliases), which gives matched skills, missing skills and an overlap fraction.
5. **Fusion.** `hybrid_score = 0.40 × skill overlap + 0.30 × meaning + 0.20 × experience fit + 0.10 × title match`. The weights live in one dictionary, `WEIGHTS` in `jobfeed/funnel.py`.
6. **Tiers.** Tier 1 means skill overlap above 0.70, experience that fits, and at least three named skills. Tier 3 means overlap below 0.40. Everything else is Tier 2.

Non-technical lanes (support, sales, writing and so on) are ranked by meaning and title only, with no tiers, because the skill ontology covers technical skills. The dashboard labels which is which.

Scores rank jobs for one resume. They are not hiring odds.

More detail, with a function-by-function lookup table: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Architecture

```mermaid
flowchart LR
  user["Browser"]
  agent["Scripts and AI agents"]
  subgraph default["UI=streamlit (default, live demo)"]
    st["frontend/<br/>Streamlit :8501"]
  end
  subgraph react["UI=react (local only)"]
    bff["services/bff<br/>Node + Express :4100<br/>serves frontend-react, checks requests"]
    api["api/<br/>FastAPI 127.0.0.1:4101"]
  end
  core["Python core<br/>jobfeed/ + backend/<br/>screening, scoring, tiers"]
  cli["scripts/prioritize.py"]
  feeds["3 job boards or<br/>saved snapshot"]

  user --> st
  user --> bff
  bff --> api
  agent --> cli
  st --> core
  api --> core
  cli --> core
  core --> feeds
```

All ranking happens in Python. The API calls the same functions the Streamlit app and the CLI call, and the browser shows results in the order it gets them. Design notes: [`docs/migration/ARCHITECTURE.md`](docs/migration/ARCHITECTURE.md); why there is no desktop or mobile app: [`docs/research/USE_CASE_DECISIONS.md`](docs/research/USE_CASE_DECISIONS.md).

## Installation

Python 3.11 or newer (the pinned numpy, pandas, PyTorch and Streamlit need it). CI runs on 3.11.

```bash
git clone https://github.com/samarthkala5/ai-job-application-prioritizer.git
cd ai-job-application-prioritizer
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # pulls CPU-only PyTorch, no CUDA download
streamlit run frontend/app.py
```

Open http://localhost:8501. The first ranking downloads the SBERT model once (about 90 MB) and takes around 20 seconds. After that the model is cached on your machine.

**Offline mode:** `PRIORITIZER_FEED=snapshot streamlit run frontend/app.py` ranks against the saved snapshot in `data/live/` and calls no job board. The model library still checks huggingface.co when it loads; add `HF_HUB_OFFLINE=1` (after the first download) to stop that. The Streamlit page also loads its fonts from Google Fonts in the browser.

**Demo links:** add `?demo=software`, `?demo=ml`, `?demo=data`, `?demo=frontend` or `?demo=embedded` to the URL to land straight on a ranked dashboard for that sample resume.

### React UI (runs locally only)

Needs Node 22.12 or newer as well as Python.

```bash
pip install -r requirements-api.txt
npm ci
npm run build
UI=react scripts/linux/run.sh      # http://127.0.0.1:4100
```

Add `PRIORITIZER_FEED=snapshot HF_HUB_OFFLINE=1` for offline use, or run `make offline UI=react`. It has resume upload and confirmation, the ranked list with a "why" panel, session history, the tracker with CSV export and import, and a banner that says when the listings are a snapshot. It does not have the landing page, FAQ, category explorer or keyword search, which are in the Streamlit app only.

![React UI: offline banner, shortlist summary, skills with the biggest payoff and the first ranked job](docs/screenshots/react_dashboard.png)

**Command line (for scripts and AI agents):**

```bash
python scripts/prioritize.py --resume resume.pdf              # readable list
python scripts/prioritize.py --resume resume.pdf --json       # JSON on stdout
python scripts/prioritize.py --resume resume.txt --offline    # snapshot, no network
```

The JSON has the tier, the score and its four parts, matched and missing skills (each with a learning link), effort vs. chance, and the best skill to learn next. Progress messages go to stderr, so stdout stays clean JSON.

A real run on the saved snapshot (first 3 of 8 jobs shown):

```console
$ HF_HUB_OFFLINE=1 python scripts/prioritize.py --resume data/resumes/resume2_ml_engineer.txt --offline
Scanned 100 listings, 15 passed screening, 8 shortlisted.

 1. [Tier 2] Electronics Engineer at Arago  score 0.497
    have: Machine Learning
    missing: PCB Design
    https://www.arbeitnow.fr/jobs/companies/arago/electronics-engineer-paris-312639
 2. [Tier 2] Research Engineer, Reinforcement Learning Systems at Mistral.ai  score 0.471
    have: Machine Learning, PyTorch
    missing: CI/CD, Distributed Systems, Python
    https://www.arbeitnow.fr/jobs/companies/mistralai/research-engineer-reinforcement-learning-systems-paris-111601
 3. [Tier 3] Research Engineer, Sandboxes at Mistral.ai  score 0.39
    have: Machine Learning
    missing: Distributed Systems, Kubernetes, Python, CI/CD
    https://www.arbeitnow.fr/jobs/companies/mistralai/research-engineer-sandboxes-paris-261028
...
Best skill to learn next: Python (https://www.google.com/search?q=Learn+Python+fast)

Scores rank jobs for this resume. They are not hiring odds.
```

The output also shows the method's limits: the first result is an electronics role matched on one skill.

**Agent skill packages:** `agensi/` holds two self-contained versions for AI agents, packaged for the Agensi marketplace. Neither needs any of the code above.

- `job-application-prioritizer/` (Lite, free): a `SKILL.md` plus three scripts. `fetch_jobs.py` downloads listings and reads no local files, `screen_jobs.py` reads the resume and filters, and `rank_jobs.py` scores and tiers with the local model. Neither of the last two makes a network call. Their output matches `scripts/prioritize.py` exactly; `tests/test_agensi_package.py` checks that.
- `job-application-prioritizer-pro/` (Pro): the same three scripts plus two that give the agent memory between runs. `track_jobs.py` keeps a local `tracker.json` (which jobs earlier runs showed, so a repeat run reports only what changed, plus applications with follow-up dates). `tailor_brief.py` lists the resume lines that prove each matched skill for a top job, so tailored bullets use only facts already in the resume. Neither touches the network.

**Docker:**

```bash
docker build -t job-prioritizer .                          # Streamlit (default)
docker run -p 8501:8501 job-prioritizer

docker build --target react -t job-prioritizer:react .     # React UI
docker run -p 127.0.0.1:4100:4100 job-prioritizer:react
```

## Results

**Dataset:** 150 labelled (resume, job) pairs: 5 student personas x 30 real jobs from the saved snapshot. Relevance labels from 0 to 3 were LLM-assisted, following the rubric in [`docs/eval_protocol.md`](docs/eval_protocol.md). There are no human labels.

**Command:** `python experiments/pooled_eval.py`

| System | NDCG@10 | P@12 |
|---|---|---|
| TF-IDF baseline | 0.647 | 0.283 |
| SBERT semantic | 0.740 | 0.334 |
| Rank fusion (semantic + coverage) | **0.746** | 0.317 |
| Hybrid score | 0.701 | 0.333 |
| Hybrid + tiers (**what the app shows**) | 0.692 | 0.333 |

0.746 is rank fusion, an experiment. The ranking in the app scores 0.692.

**The baseline reads less text.** In the table above TF-IDF sees only the first 1,000 characters of each post and the other systems see all of it. With the same text for everyone (`python experiments/text_length_check.py`):

| System | NDCG@10, 1,000 characters | NDCG@10, full text |
|---|---|---|
| TF-IDF | 0.647 | 0.715 |
| SBERT semantic | 0.704 | 0.740 |
| Rank fusion | 0.746 | 0.746 |
| Hybrid score | 0.738 | 0.701 |
| Hybrid + tiers | 0.738 | 0.692 |

What the numbers say, failures included:

- Meaning-based matching scores higher than keyword matching by 0.093 NDCG@10 in the published setup, and by 0.025 when both read the full text.
- On full text the app's order (0.692) is below both keyword matching (0.715) and pure semantic matching (0.740). What the hybrid buys is explanation: every job carries matched skills, missing skills and a tier rule you can check.
- For the Frontend persona, TF-IDF wins (0.811 against 0.438 for the app's order), because frontend posts are keyword-heavy (React, CSS, TypeScript).
- Five personas and LLM labels are too few to rank these systems with confidence. Treat it as a sanity check, not a benchmark.

Full per-persona tables: [`results/ranking_validation.md`](results/ranking_validation.md).

**Tests:** 603 pytest tests (570 before the React migration), 16 BFF tests, 19 React tests and 4 end-to-end tests in a real browser.

**Parity of the two UIs, offline:** the API's report is identical to the CLI's for all 5 sample resumes, its shortlist equals the Streamlit wizard's for 7 cases (`tests/test_api_parity.py`), and the React page shows the same order, tiers, scores and missing counts as Streamlit for 3 samples (`npm run e2e`).

## Project layout

```
backend/parsers/     PDF and DOCX text extraction
backend/matching/    SBERT embeddings, cosine similarity, skill ontology matching
jobfeed/             job-board adapters, dedupe, categories, screening, funnel and tiers
frontend/            Streamlit app: app.py entry point + ui_* modules, style.css
api/                 FastAPI adapter for the React UI (no ranking code)
services/bff/        Node + Express server for the React UI
frontend-react/      React + TypeScript UI, unit and end-to-end tests
packages/shared-types/  TypeScript shapes of the API responses
scripts/             prioritize.py command-line ranker, linux/run.sh
agensi/              standalone agent skills: Lite (3 scripts) and Pro (5 scripts)
experiments/         evaluation scripts and results
tests/               pytest suite (no network: the feed is patched to the snapshot)
docs/                architecture guide, evaluation protocol, research, migration notes
```

## Deployment

The live demo runs on Streamlit Community Cloud, straight from this repository's `main` branch, with `frontend/app.py` as the entry point. Every push to `main` redeploys it. `requirements.txt` pulls CPU-only PyTorch, which keeps the install small enough for the free tier.

To deploy your own copy: fork the repo, open [share.streamlit.io](https://share.streamlit.io), choose **Create app**, pick the fork, branch `main` and main file `frontend/app.py`, then press **Deploy**. Python 3.11 or newer.

## Development

```bash
pip install -r requirements-dev.txt
npm ci
ruff check . && ruff format --check .
python -m pytest tests -q
npm run typecheck && npm test && npm run build
npm run e2e                  # first: npm exec -w frontend-react -- playwright install chromium
```

`make lint`, `make test` and `make e2e` run the same steps. GitHub Actions runs them on every push, builds both Docker images, starts them, and compares the CLI with the API inside the React container.

## Privacy

Your resume is read in memory. Neither UI writes it to disk or logs it. History and tracker data last as long as your session (Streamlit) or your browser tab (React), unless you export them. The React UI sends tracker rows to its server to count them and to build the CSV; the server does not store them.

- **Run locally:** the resume never leaves your machine. Network calls are the public job-board APIs, the model download and load check at Hugging Face, and Google Fonts for the Streamlit page. None of them carry resume text.
- **Live demo:** the resume is uploaded to the Streamlit Community Cloud server that runs the app, processed in memory for your session, and not stored by the app. For a sensitive resume, run it locally.
- **React UI:** the browser sends the resume to the server that runs the UI. The API listens on 127.0.0.1 only and the file name is not sent. There is no login, so do not expose it on a public network.

## Limits

- The skill ontology covers about 100 technical skills, so non-technical roles get no tiers.
- English-language listings only. For non-technical lanes the wizard checks the title only, so some non-English posts get through (18 of 62 such listings in the saved snapshot).
- The listings are remote and hybrid jobs from three boards. This is not a complete market.
- Effort-in-weeks and demand figures are hand-set estimates, not measured data.
- The evaluation is small and its labels are LLM-assisted.
- CSV exports are not protected against spreadsheet formulas in job titles. Titles come from third-party boards.
- Job data belongs to the boards. Remotive asks for a link and credit and advises at most 4 fetches a day; Arbeitnow asks commercial users to arrange a fee.

## License

No license file yet, so default copyright applies. See [LICENSE_DECISION_NEEDED.md](LICENSE_DECISION_NEEDED.md).

## Team

Samarth Kala, Pradnya Pagare and Princy Shekhaliya. Guide: Prof. PK Shah, Department of ECE, SVNIT Surat.
