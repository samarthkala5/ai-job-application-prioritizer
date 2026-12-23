# How the Job Application Prioritizer is built

A map for the viva. Every box in the diagrams names the file and the function that does the job, so when the professor asks "where does that happen?", you can open the file and point at it.

Line numbers were last checked on 22 December 2026. In VS Code press `Cmd+P` (Mac) or `Ctrl+P` (Windows), type `jobfeed/funnel.py:277` and it jumps straight to the line.

---

This map covers the Streamlit app and the Python core. The optional React UI, its Node layer and the HTTP adapter are described in [`migration/ARCHITECTURE.md`](migration/ARCHITECTURE.md).

---

## 1. The whole system on one page

Four layers. Jobs come in on the left, the resume comes in on the right, they meet in the matching core, and the student only ever sees the last layer.

```mermaid
flowchart TB
  classDef ext fill:#ffffff,stroke:#94a3b8,color:#334155
  classDef jobs fill:#e8f0fe,stroke:#2457C5,color:#18233A
  classDef cv fill:#fff4d6,stroke:#C98512,color:#18233A
  classDef core fill:#e6f4ea,stroke:#1E7A4C,color:#18233A
  classDef ui fill:#fde8e4,stroke:#D23F2A,color:#18233A
  classDef ops fill:#f1f5f9,stroke:#64748b,color:#18233A

  subgraph L1["1 · JOBS IN  (folder jobfeed/)"]
    A1["Arbeitnow API"]:::ext
    A2["Remotive API"]:::ext
    A3["Jobicy API"]:::ext
    S["sources/arbeitnow.py, remotive.py, jobicy.py<br/>fetch() + _strip_html()<br/>one adapter per board, HTML cleaned"]:::jobs
    F["live_fetcher.py<br/>fetch_live_jobs()<br/>3 boards in parallel, 15-min cache,<br/>offline snapshot if boards are down"]:::jobs
    D["dedupe.py<br/>deduplicate_jobs()<br/>TF-IDF cosine > 0.90 = same job"]:::jobs
    C["categories.py<br/>categorize()<br/>33 job lanes"]:::jobs
    A1 --> S
    A2 --> S
    A3 --> S
    S --> F --> D --> C
  end

  subgraph L2["2 · RESUME IN  (folder backend/parsers/)"]
    U["PDF, DOCX or pasted text"]:::ext
    P["pdf_parser.py parse_pdf()  (PyMuPDF)<br/>docx_parser.py parse_docx()  (python-docx)"]:::cv
    R["frontend/ui_feed.py read_profile()<br/>title, years, skills, suggested lanes"]:::cv
    U --> P --> R
  end

  subgraph L3["3 · MATCHING CORE  (jobfeed/funnel.py run_funnel)"]
    M1["_tfidf_recall()<br/>cheap pass keeps the 100 closest jobs"]:::core
    M2["filters.py<br/>is_early_career(), is_probably_english(),<br/>is_technical_role()"]:::core
    M3["backend/matching/pipeline.py analyze()<br/>MiniLM meaning score + skill match"]:::core
    M4["score_jobs() → hybrid_score()<br/>0.40 skills + 0.30 meaning<br/>+ 0.20 experience + 0.10 title"]:::core
    M5["classify_tier()<br/>Tier 1 apply now, 2 learn one skill, 3 later"]:::core
    M6["sort, company cap (2 per company), top 12"]:::core
    M1 --> M2 --> M3 --> M4 --> M5 --> M6
  end

  subgraph L4["4 · WHAT THE STUDENT SEES  (frontend/, Streamlit)"]
    direction LR
    W["render_wizard()<br/>4 steps: profile, lanes, review, dashboard"]:::ui
    DB["render_dashboard()<br/>KPIs, plan this week, why-this-job panel"]:::ui
    T["render_tracker()<br/>saved → applied → interview → offer, CSV"]:::ui
  end

  C --> M1
  R --> M1
  M6 --> W
  W --> DB --> T

  subgraph L5["OFFLINE: proving it works  (experiments/, tests/)"]
    direction LR
    E1["pooled_eval.py<br/>150 resume-job pairs, NDCG@10, P@12"]:::ops
    E2["baselines.py<br/>TF-IDF keyword baseline"]:::ops
    E3["log_to_mlflow.py<br/>MLflow run log"]:::ops
    E4["tests/  603 pytest tests<br/>.github/workflows/ci.yml on every push"]:::ops
  end
  T ~~~ E1
```

**What to say:** "The app has four layers. Three job boards feed in, the resume is parsed, and the matching core narrows 250 postings to about 10 and explains each one. Separately, we evaluated the ranking on 150 graded pairs, and 603 tests run on every push."

---

## 2. What happens when the student clicks "Rank my jobs"

Follow one click through the code. This is the best answer to "walk me through the flow".

```mermaid
sequenceDiagram
  autonumber
  actor S as Student
  participant UI as frontend/ (Streamlit)
  participant P as backend/parsers
  participant FEED as jobfeed/live_fetcher.py
  participant FUN as jobfeed/funnel.py
  participant ML as backend/matching
  participant INS as jobfeed/insights.py

  S->>UI: uploads resume (step 1)
  UI->>P: _read_upload() calls parse_pdf() or parse_docx()
  UI->>UI: read_profile(): title, years, skills, lanes
  S->>UI: confirms profile, picks lanes (step 2)
  UI->>FEED: load_feed() calls fetch_live_jobs()
  FEED-->>UI: ~250 cleaned, de-duplicated postings
  S->>UI: clicks "Rank my jobs" (step 3)
  UI->>FUN: run_ranking() → rank_subset() → run_funnel()
  FUN->>FUN: _tfidf_recall() keeps top 100
  FUN->>FUN: screening filters drop senior / non-English / non-tech
  FUN->>ML: analyze(): embed_long_text() + match_resume_to_job()
  ML-->>FUN: meaning score, matched and missing skills
  FUN->>FUN: score_jobs(): hybrid_score() + classify_tier()
  FUN-->>UI: top 12, sorted by tier then score
  UI->>INS: time_saved(), skill_payoff()
  UI-->>S: dashboard (step 4) with reasons for every job
```

---

## 3. The funnel, with today's real numbers

From the live run on 8 Dec with the ML-engineer sample resume.

```mermaid
flowchart LR
  classDef n fill:#ffffff,stroke:#18233A,color:#18233A
  classDef r fill:#fde8e4,stroke:#D23F2A,color:#18233A
  A["250 live postings<br/>fetch_live_jobs()"]:::n --> B["67 in your lanes<br/>categorize() + ui_feed.py _jobs_in_lanes()"]:::n
  B --> C["22 pass screening<br/>filters.py"]:::n
  C --> D["9 on the shortlist<br/>run_funnel(): skills ≥ 2, tiers, company cap"]:::r
```

---

## 4. How one job gets its score

Worked example from the deck: Embedded sample, job #1 = **0.82, Tier 1**.

```mermaid
flowchart LR
  classDef in fill:#ffffff,stroke:#94a3b8,color:#18233A
  classDef op fill:#e6f4ea,stroke:#1E7A4C,color:#18233A
  classDef out fill:#fde8e4,stroke:#D23F2A,color:#18233A
  S1["Skill overlap 1.00<br/>skill_matcher.py match_resume_to_job()"]:::in -->|× 0.40| H
  S2["Meaning 0.56<br/>embeddings.py embed_long_text()<br/>+ similarity.py compute_cosine_similarity()"]:::in -->|× 0.30| H
  S3["Experience 1.00<br/>text_signals.py experience_alignment()"]:::in -->|× 0.20| H
  S4["Title 0.54<br/>funnel.py _title_matches()"]:::in -->|× 0.10| H
  H["hybrid_score()<br/>= 0.82"]:::op --> T["classify_tier()<br/>skills > 0.70 and experience > 0.5<br/>and ≥ 3 skills named → Tier 1"]:::out
```

The weights live in one dictionary: `WEIGHTS` at `jobfeed/funnel.py:54`.

---

## 5. "Which function does that?" (the lookup table)

| What the app does | File | Function | Line |
|---|---|---|---|
| Talks to each job board | `jobfeed/sources/arbeitnow.py`, `remotive.py`, `jobicy.py` | `fetch()` | 150 / 94 / 86 |
| Strips HTML and escaped text from postings | same three files | `_strip_html()` | 80 / 23 / 40 |
| Fetches all boards in parallel, caches, falls back offline | `jobfeed/live_fetcher.py` | `fetch_live_jobs()` | 281 |
| Offline snapshot for when boards are down | `jobfeed/live_fetcher.py` | `load_snapshot()`, `save_snapshot()` | 153, 183 |
| One job record shape for all boards | `jobfeed/schema.py` | `JobPosting` | 9 |
| Removes duplicate postings | `jobfeed/dedupe.py` | `deduplicate_jobs()` | 59 |
| Puts each job in one of 33 lanes | `jobfeed/categories.py` | `categorize()` | 626 |
| Suggests lanes from the resume | `jobfeed/categories.py` | `suggest_categories()` | 655 |
| Reads a PDF resume | `backend/parsers/pdf_parser.py` | `parse_pdf()` | 69 |
| Reads a Word resume | `backend/parsers/docx_parser.py` | `parse_docx()` | 90 |
| Handles the upload button | `frontend/ui_feed.py` | `_read_upload()` | 159 |
| Finds skills in any text (100-skill list, aliases) | `backend/matching/skill_extractor.py` | `extract_skills()`, `SkillOntology.normalize()` | 281, 155 |
| The 100 skills themselves | `data/skill_ontology.json` | (data file) | |
| Skills you have vs skills you lack | `backend/matching/skill_matcher.py` | `match_resume_to_job()` | 105 |
| Loads the MiniLM language model | `backend/matching/embeddings.py` | `_get_model()` | 70 |
| Sliding window over long postings (128 words, step 64) | `backend/matching/embeddings.py` | `embed_long_text()` | 157 |
| Cosine similarity | `backend/matching/similarity.py` | `compute_cosine_similarity()` | 19 |
| Meaning + skills for one resume-job pair | `backend/matching/pipeline.py` | `analyze()` | 49 |
| The whole ranking, start to finish | `jobfeed/funnel.py` | `run_funnel()` | 277 |
| Cheap first pass (TF-IDF, keep 100) | `jobfeed/funnel.py` | `_tfidf_recall()` | 263 |
| Drops senior roles | `jobfeed/filters.py` | `is_early_career()` | 67 |
| Drops non-English postings | `jobfeed/filters.py` | `is_probably_english()` | 261 |
| Drops sales, office, HR roles | `jobfeed/filters.py` | `is_technical_role()` | 168 |
| Years of experience from text | `jobfeed/text_signals.py` | `extract_resume_years()`, `extract_required_years()` | 99, 104 |
| Experience score (1 / 0.5 / 0) | `jobfeed/text_signals.py` | `experience_alignment()` | 109 |
| Resume title vs job title | `jobfeed/text_signals.py`, `jobfeed/funnel.py` | `extract_resume_title()`, `_title_matches()` | 165, 118 |
| The four weights | `jobfeed/funnel.py` | `WEIGHTS` | 54 |
| Weighted sum | `jobfeed/funnel.py` | `hybrid_score()` | 143 |
| Tier 1 / 2 / 3 rule | `jobfeed/funnel.py` | `classify_tier()` | 161 |
| Scores every job | `jobfeed/funnel.py` | `score_jobs()` | 201 |
| At most 2 jobs per company | `jobfeed/funnel.py` | inside `run_funnel()`, `COMPANY_CAP` | 277, 67 |
| Non-tech lanes ranked by meaning only | `jobfeed/insights.py` | `rank_by_meaning()` | 110 |
| "16.3 hours saved" | `jobfeed/insights.py` | `time_saved()` | 21 |
| Which missing skill moves most jobs up a tier | `jobfeed/insights.py` | `skill_payoff()` | 37 |
| Quick win / Worth it / Skip for now | `jobfeed/skills_meta.py` | `rank_missing_skills()`, `verdict_for()` | 251, 182 |
| The 4-step wizard | `frontend/ui_wizard.py` | `render_wizard()` | 344 |
| Runs the ranking when you click | `frontend/ui_wizard.py`, `frontend/ui_feed.py` | `run_ranking()` → `rank_subset()` | 289, 319 |
| Dashboard | `frontend/ui_dashboard.py` | `render_dashboard()` | 186 |
| "Why this job?" panel | `frontend/ui_views.py` | `_why_panel()` | 218 |
| Application tracker and CSV | `frontend/ui_tracker.py` | `render_tracker()`, `add_to_tracker()`, `tracker_csv()` | 161, 50, 118 |
| App entry point | `frontend/app.py` | `main()` | 64 |
| Evaluation: NDCG@10 and P@12 | `experiments/pooled_eval.py` | `main()`, `calculate_p12()` | 83, 46 |
| Keyword baseline we compare against | `experiments/baselines.py` | `rank_jobs_tfidf()` | 9 |
| The 150 graded pairs | `data/labels.csv`, `data/pool_to_label.csv` | (data files) | |
| Logs results to MLflow | `experiments/log_to_mlflow.py` | (script) | |
| Tests run on every push | `.github/workflows/ci.yml` | (CI config) | |
| One-command run anywhere | `Dockerfile` | (container config) | |

---

## 6. The tech stack, most important first

| Rank | Tool | What it does here | Where | Why we chose it |
|---|---|---|---|---|
| 1 | **Sentence-Transformers, all-MiniLM-L6-v2** (PyTorch, Hugging Face) | Turns text into 384-number meaning vectors | `backend/matching/embeddings.py` | 22M parameters, runs on a laptop CPU, no paid API. This is what beat keywords: NDCG@10 0.740 vs 0.647. |
| 2 | **scikit-learn** | TF-IDF recall, cosine similarity, de-duplication, NDCG | `funnel.py`, `dedupe.py`, `pooled_eval.py` | Standard, tested, and the keyword baseline had to be a fair one. |
| 3 | **Our 100-skill ontology** + regex | Finds skills, folds aliases (k8s → Kubernetes) | `skill_extractor.py`, `data/skill_ontology.json` | A skill list you can check by eye. It carries the biggest weight (0.40) because the student can act on it. |
| 4 | **Streamlit** | The whole web app | `frontend/app.py`, `frontend/ui_*.py` | A full UI in Python, no separate frontend team. |
| 5 | **Job board APIs** (Arbeitnow, Remotive, Jobicy) + `urllib` | Live postings | `jobfeed/sources/` | Free, public, no key needed. |
| 6 | **PyMuPDF, python-docx** | Read PDF and Word resumes | `backend/parsers/` | Fast, pure Python install. |
| 7 | **pytest + GitHub Actions** | 603 tests on every push | `tests/`, `.github/workflows/ci.yml` | Every bug we found got a test so it can't come back. |
| 8 | **Docker, Streamlit Community Cloud** | Same app on any machine, public demo link | `Dockerfile` | One command to run, and a link the panel can open. |
| 9 | **MLflow, pandas, NumPy** | Evaluation tables and run logs | `experiments/` | Keeps every evaluation run reproducible. |
| 10 | **ChatGPT** (offline only) | Graded the 150 test pairs 0 to 3 under a written rubric | `data/labels.csv` | Not used inside the app. We say up front these are LLM labels. |

---

## 7. Folder map

```
ai-job-application-prioritizer/
├── frontend/
│   ├── app.py              entry point: page setup and layout
│   ├── ui_*.py             one module per area: wizard, dashboard, tracker, feed
│   └── samples.py          the sample resumes in the dropdown
├── backend/
│   ├── parsers/            pdf_parser.py, docx_parser.py
│   └── matching/           embeddings.py, similarity.py, skill_extractor.py,
│                           skill_matcher.py, pipeline.py (analyze)
├── jobfeed/
│   ├── sources/            arbeitnow.py, remotive.py, jobicy.py
│   ├── live_fetcher.py     parallel fetch, cache, offline fallback
│   ├── schema.py           JobPosting
│   ├── dedupe.py           near-duplicate removal
│   ├── categories.py       33 lanes
│   ├── filters.py          screening rules
│   ├── funnel.py           run_funnel, hybrid score, tiers  ← the heart
│   ├── insights.py         time saved, skill payoff, meaning-only ranking
│   └── skills_meta.py      effort vs chance for missing skills
├── data/                   skill_ontology.json, labels.csv, live/snapshot_latest.json
├── experiments/            pooled_eval.py, baselines.py, log_to_mlflow.py
├── tests/                  30 test files, 603 tests
├── Dockerfile
└── .github/workflows/ci.yml
```

---

## 8. Cross-questions: what to open and what to say

**"Where is the main logic?"**
Open `jobfeed/funnel.py`, scroll to `run_funnel()` at line 277. The docstring at the top of the file lists all 8 stages in order. Read them out.

**"How do you handle postings longer than the model's limit?"**
Open `backend/matching/embeddings.py:157`, `embed_long_text()`. MiniLM reads 256 word pieces. We cut the posting into 128-word windows that step 64 words, embed each, and average them. Same idea as overlapping frames before a short-time Fourier transform.

**"Why these weights, 0.40 / 0.30 / 0.20 / 0.10?"**
Open `jobfeed/funnel.py:54`. Skills get the most because the student can check and act on them. We tried 0.30 / 0.50 / 0.10 / 0.10 and it scored 0.719, higher, but picking weights on the same 150 labels we test on is overfitting, so we kept the planned weights.

**"How do you decide the tier?"**
Open `classify_tier()` at `funnel.py:161`. Tier 1 needs skill overlap above 70%, experience above 0.5 and at least 3 skills named in the posting. Below 40% overlap is Tier 3. Everything else is Tier 2.

**"Why at least 3 skills for Tier 1?"**
Same function. An office job that only says "Excel" gave a 100% match. One skill is not evidence. There is a test for it in `tests/test_tiers.py`.

**"How do you find skills? Isn't that just keyword matching?"**
Open `backend/matching/skill_extractor.py`. It uses a fixed list of 100 skills with aliases and word-boundary regex. "C++" has its own pattern so it doesn't match "C". The French word "C'est" used to count as the C language; the single-letter guard near the top of that file fixed that. Keywords are one of four parts; meaning (MiniLM) is another.

**"How do you know the ranking is good?"**
Open `experiments/pooled_eval.py`. 5 personas × 30 jobs = 150 pairs, graded 0 to 3. We report NDCG@10 and P@12 for TF-IDF, embeddings only, fusion, and our hybrid. Embeddings scored 0.740 against 0.647 for keywords, but the keyword baseline read only the first 1,000 characters of each post; on full text it scores 0.715 (`experiments/text_length_check.py`). Our hybrid scores 0.692: about 0.05 below embeddings, which buys a reason and a tier on every job.

**"Where did it fail?"**
Frontend developer persona: hybrid scored 0.438 while TF-IDF scored 0.811. Frontend posts are lists of exact names (React, TypeScript, Next.js), and an averaged embedding blurs them. We show this on slide 19.

**"What if the job boards are down during the demo?"**
Open `jobfeed/live_fetcher.py:281`. If the fetch fails, it loads `data/live/snapshot_latest.json`, and the app shows a notice saying the data is a snapshot.

**"Do you store resumes?"**
No. The file is read in memory (`_read_upload()` in `frontend/ui_feed.py:159`) and nothing is written to disk or a database.

**"How do you test it?"**
Run `pytest tests` in the project folder: 603 tests. GitHub runs them on every push (`.github/workflows/ci.yml`).

**"How would someone else run it?"**
`docker build -t prioritizer . && docker run -p 8501:8501 prioritizer`, or `streamlit run frontend/app.py`.

**"What is the ECE connection?"**
Cosine similarity is a normalised inner product, the same statistic a matched filter computes against a template. The sliding window is framing a long signal. IDF is Shannon's self-information in spirit: a rare word carries more information.
