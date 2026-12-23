"""Score every system on the same job text, short and full.

pooled_eval.py gives TF-IDF the 1,000-character descriptions stored in
data/pool_to_label.csv and gives the other systems the full snapshot text.
This prints each system on both inputs, with the same labels and metrics.
It writes no files.

    python experiments/text_length_check.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import ndcg_score
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.matching.pipeline import analyze  # noqa: E402
from experiments.generate_pool import SAMPLE_RESUMES  # noqa: E402
from experiments.pooled_eval import _percentile_rank, calculate_p12, tier_sort_score  # noqa: E402
from jobfeed.funnel import score_jobs  # noqa: E402


def orderings(resume: str, jobs: list[dict]) -> dict[str, np.ndarray]:
    """One score per job for each system, as pooled_eval.py defines them."""
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform([j["description"] for j in jobs])
    tfidf = cosine_similarity(vectorizer.transform([resume]), matrix)[0]
    found = {a.job_id: a for a in analyze(resume, jobs, chunked=True)}
    semantic = np.array([found[j["id"]].semantic_score for j in jobs])
    coverage = np.array([found[j["id"]].coverage or 0.0 for j in jobs])
    ranks = zip(_percentile_rank(semantic), _percentile_rank(coverage), strict=True)
    scored = {s["id"]: s for s in score_jobs(resume, jobs)}
    hybrid = [scored[j["id"]]["hybrid_score"] for j in jobs]
    return {
        "TF-IDF": tfidf,
        "SBERT semantic": semantic,
        "Rank fusion": np.array([(s + c) / 2 if c > 0 else s for s, c in ranks]),
        "Hybrid score": np.array(hybrid),
        "Hybrid + tiers": np.array(
            [tier_sort_score(scored[j["id"]]["tier"], h) for j, h in zip(jobs, hybrid, strict=True)]
        ),
    }


def main() -> None:
    pool = pd.read_csv(ROOT / "data" / "pool_to_label.csv")
    pool["label"] = pd.read_csv(ROOT / "data" / "labels.csv")["label"].to_numpy()
    raw = json.loads((ROOT / "data" / "live" / "snapshot_latest.json").read_text("utf-8"))
    snapshot = {j["id"]: j for j in raw}

    table: dict[str, dict[str, float]] = {}
    for column in ("1,000 characters", "full text"):
        per_persona: dict[str, list[tuple[float, float]]] = {}
        for name, resume in SAMPLE_RESUMES.items():
            group = pool[pool["resume_name"] == name]
            texts = (
                group["description"]
                if column == "1,000 characters"
                else [snapshot[i]["description_text"] for i in group["job_id"]]
            )
            jobs = [
                {"id": i, "title": snapshot[i]["title"], "description": d}
                for i, d in zip(group["job_id"], texts, strict=True)
            ]
            labels = group["label"].to_numpy()
            for system, scores in orderings(resume, jobs).items():
                # Rounded per persona before averaging, as pooled_eval.py does.
                per_persona.setdefault(system, []).append(
                    (
                        round(ndcg_score([labels], [scores], k=10), 3),
                        round(calculate_p12(labels, scores), 3),
                    )
                )
        for system, values in per_persona.items():
            ndcg, p12 = np.mean(values, axis=0)
            table.setdefault(system, {})[f"NDCG@10, {column}"] = round(float(ndcg), 3)
            table[system][f"P@12, {column}"] = round(float(p12), 3)
    print(pd.DataFrame.from_dict(table, orient="index").to_string())


if __name__ == "__main__":
    main()
