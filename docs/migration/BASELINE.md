# Baseline before the React and TypeScript migration

Recorded on 23 December 2026 at commit `f5b8d5d`, the state of `main`.
Raw output of every command below is in [`baseline/`](baseline/).

## Architecture

```mermaid
flowchart LR
  boards["Arbeitnow, Remotive, Jobicy"] --> feed["jobfeed/live_fetcher.py"]
  snap["data/live/snapshot_latest.json"] --> feed
  resume["Resume: PDF, DOCX, text"] --> parsers["backend/parsers"]
  feed --> funnel["jobfeed/funnel.py run_funnel"]
  parsers --> funnel
  funnel --> match["backend/matching: MiniLM + skill ontology"]
  funnel --> st["frontend/ Streamlit app"]
  funnel --> cli["scripts/prioritize.py"]
  agensi["agensi/ standalone scripts"] -. "own copy, parity tests" .- cli
```

There is no HTTP API, no database and no account. Session state (history,
tracker) lives in the Streamlit session.

## File tree

```
backend/matching/     embeddings, similarity, skill extractor and matcher
backend/parsers/      PDF and DOCX text extraction
jobfeed/              sources, fetcher, dedupe, categories, filters, funnel, insights
frontend/             Streamlit app: app.py, ui_*.py, style.css, samples.py
scripts/              prioritize.py (CLI), fetch_snapshot.py
agensi/               two self-contained agent skill packages
experiments/          evaluation and plotting scripts
data/                 skill ontology, snapshot, evaluation pool and labels
results/              evaluation outputs
tests/                pytest suite
.github/workflows/    ci.yml: ruff, pytest, docker build
```

## Commands and results

Machine: macOS arm64, Python 3.11.14, packages pinned in
`requirements-dev.txt`, MiniLM model already cached.

| Command | Result | Log |
|---|---|---|
| `ruff check . && ruff format --check .` | pass, 84 files formatted | [ruff.txt](baseline/ruff.txt) |
| `HF_HUB_OFFLINE=1 python -m pytest tests -q -rs` | 570 passed, 0 skipped, 88 s | [pytest.txt](baseline/pytest.txt) |
| `HF_HUB_OFFLINE=1 python experiments/pooled_eval.py` | exit 0, result CSVs unchanged | [pooled_eval.txt](baseline/pooled_eval.txt) |
| `python scripts/prioritize.py --resume data/resumes/resume2_ml_engineer.txt --offline` | 100 scanned, 15 screened in, 8 ranked, 6.2 to 6.5 s wall time (3 runs) | [cli_usage.txt](baseline/cli_usage.txt) |
| `docker build` | not run locally, CI runs it | |

[cli_offline_golden.json](baseline/cli_offline_golden.json) holds the CLI's
order, tiers and scores for the five sample resumes on the saved snapshot, for
before and after comparison.

## Metrics

Macro average over 5 personas, 30 jobs each, 150 labelled pairs.

| System | NDCG@10 | P@12 | Matches README |
|---|---|---|---|
| TF-IDF baseline | 0.647 | 0.283 | yes |
| SBERT semantic | 0.740 | 0.334 | yes |
| Rank fusion | 0.746 | 0.317 | yes |
| Hybrid score | 0.701 | 0.333 | yes |
| Hybrid + tiers, the app's order | 0.692 | 0.333 | yes |

Rank fusion (0.746) is not what the app shows. The app shows hybrid + tiers
(0.692).

### What the table does not say

**The TF-IDF baseline reads less text than the other systems.**
`experiments/pooled_eval.py` fits TF-IDF on the `description` column of
`data/pool_to_label.csv`, which `generate_pool.py` cuts to 1,000 characters.
The other four systems read the full snapshot description (median 5,786
characters, longest 16,923). Measured with the same code and labels:

| System | NDCG@10, 1,000 characters | NDCG@10, full text |
|---|---|---|
| TF-IDF | 0.647 | 0.715 |
| SBERT semantic | 0.704 | 0.740 |
| Rank fusion | 0.746 | 0.746 |
| Hybrid score | 0.738 | 0.701 |
| Hybrid + tiers | 0.738 | 0.692 |

On full text, TF-IDF (0.715) is above the app's order (0.692). With 5 personas
these gaps are too small to rank the systems with confidence.

**Labels.** 0 to 3 relevance, LLM-assisted (a comment in `pooled_eval.py` names
ChatGPT). Label counts: 74 zeros, 48 ones, 22 twos, 6 threes. No human labels
and no agreement score. The protocol in `docs/eval_protocol.md` asks for two
human labellers and at least 8 resumes; that run has not happened.

## Problems found while taking the baseline

1. `PRIORITIZER_FEED=snapshot` stops job board calls, but loading the model
   still tried `huggingface.co` 21 times in one CLI run. With
   `HF_HUB_OFFLINE=1` it made 0 network attempts.
2. `frontend/ui_wizard.py` `_plan` passes `job.get("description")` to the
   English filter. The field is `description_text`, so non-technical listings
   are screened on the title only. On the snapshot, 62 of 62 non-technical
   listings pass; with the description, 44 would.
3. There is no LICENSE file.

## Risks for the migration

- Streamlit Community Cloud deploys `main` using `requirements.txt`. New
  dependencies must go in a separate file.
- PyTorch makes installs and images large and CI slow.
- A React UI that re-implements any ranking step could drift from Python.
- The snapshot is from 6 December 2026 and has Arbeitnow (87) and Remotive (13)
  listings, none from Jobicy.
