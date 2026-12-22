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

![The dashboard: ranked jobs, tier split, skills with the biggest payoff and a plan for the week](docs/screenshots/ui_dashboard.png)

---

## What it does

- **Pulls live remote listings** from three public job boards (Arbeitnow, Remotive, Jobicy). They refresh every 15 minutes, and a saved snapshot covers the times the boards are down.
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

**Offline mode:** `PRIORITIZER_FEED=snapshot streamlit run frontend/app.py` ranks against the saved snapshot in `data/live/` and makes no network calls.

**Demo links:** add `?demo=software`, `?demo=ml`, `?demo=data`, `?demo=frontend` or `?demo=embedded` to the URL to land straight on a ranked dashboard for that sample resume.

**Command line (for scripts and AI agents):**

```bash
python scripts/prioritize.py --resume resume.pdf              # readable list
python scripts/prioritize.py --resume resume.pdf --json       # JSON on stdout
python scripts/prioritize.py --resume resume.txt --offline    # snapshot, no network
```

The JSON has the tier, the score and its four parts, matched and missing skills (each with a learning link), effort vs. chance, and the best skill to learn next. Progress messages go to stderr, so stdout stays clean JSON.

**Agent skill packages:** `agensi/` holds two self-contained versions for AI agents, packaged for the Agensi marketplace. Neither needs any of the code above.

- `job-application-prioritizer/` (Lite, free): a `SKILL.md` plus three scripts. `fetch_jobs.py` downloads listings and reads no local files, `screen_jobs.py` reads the resume and filters, and `rank_jobs.py` scores and tiers with the local model. Neither of the last two makes a network call. Their output matches `scripts/prioritize.py` exactly; `tests/test_agensi_package.py` checks that.
- `job-application-prioritizer-pro/` (Pro): the same three scripts plus two that give the agent memory between runs. `track_jobs.py` keeps a local `tracker.json` (which jobs earlier runs showed, so a repeat run reports only what changed, plus applications with follow-up dates). `tailor_brief.py` lists the resume lines that prove each matched skill for a top job, so tailored bullets use only facts already in the resume. Neither touches the network.

**Docker:**

```bash
docker build -t job-prioritizer .
docker run -p 8501:8501 job-prioritizer
```

## Evaluation

The evaluation set is 150 labelled (resume, job) pairs: 5 student personas × 30 real jobs from a live snapshot. The 0-3 relevance labels were LLM-assisted, following the rubric in [`docs/eval_protocol.md`](docs/eval_protocol.md). Reproduce with `python experiments/pooled_eval.py`.

| System | NDCG@10 | P@12 |
|---|---|---|
| TF-IDF baseline | 0.647 | 0.283 |
| SBERT semantic | 0.740 | 0.334 |
| Rank fusion (semantic + coverage) | **0.746** | 0.317 |
| Hybrid score | 0.701 | 0.333 |
| Hybrid + tiers (what the app shows) | 0.692 | 0.333 |

What the numbers say, failures included:

- Meaning-based matching beats keyword matching by about 0.09 NDCG@10.
- On NDCG alone, the tiered order the app shows ranks below pure semantic. The trade buys explainability: every job carries matched skills, missing skills and a tier rule you can check.
- For the Frontend persona, TF-IDF wins (0.811), because frontend posts are keyword-heavy (React, CSS, TypeScript).
- The labels are LLM-assisted, and the dataset is small. Treat this as a sanity check, not a benchmark.

Full per-persona tables: [`results/ranking_validation.md`](results/ranking_validation.md).

## Project layout

```
backend/parsers/     PDF and DOCX text extraction
backend/matching/    SBERT embeddings, cosine similarity, skill ontology matching
jobfeed/             job-board adapters, dedupe, categories, screening, funnel and tiers
frontend/            Streamlit app: app.py entry point + ui_* modules, style.css
scripts/             prioritize.py command-line ranker
agensi/              standalone agent skills: Lite (3 scripts) and Pro (5 scripts)
experiments/         evaluation scripts and results
tests/               pytest suite (no network: the feed is patched to the snapshot)
docs/                architecture guide, evaluation protocol, screenshots
```

## Deployment

The live demo runs on Streamlit Community Cloud, straight from this repository's `main` branch, with `frontend/app.py` as the entry point. Every push to `main` redeploys it. `requirements.txt` pulls CPU-only PyTorch, which keeps the install small enough for the free tier.

To deploy your own copy: fork the repo, open [share.streamlit.io](https://share.streamlit.io), choose **Create app**, pick the fork, branch `main` and main file `frontend/app.py`, then press **Deploy**. Python 3.11 or newer.

## Development

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
python -m pytest tests -q
```

GitHub Actions runs lint, the full test suite and a Docker build on every push.

## Privacy

Your resume is read in memory for your session. The app never writes it to disk or logs it. History and tracker data live in your session until you export them.

- **Run locally:** the resume never leaves your machine. The only network calls are the public job-board APIs and the one-time model download from Hugging Face.
- **Live demo:** the resume is uploaded to the Streamlit Community Cloud server that runs the app, processed in memory for your session, and not stored by the app. For a sensitive resume, run it locally.

## Limitations

- The skill ontology covers about 100 technical skills, so non-technical roles get no tiers.
- English-language listings only.
- The listings are remote and hybrid jobs from three boards. This is not a complete market.
- Effort-in-weeks and demand figures are hand-set estimates, not measured data.

## Team

Samarth Kala, Pradnya Pagare and Princy Shekhaliya. Guide: Prof. PK Shah, Department of ECE, SVNIT Surat.
