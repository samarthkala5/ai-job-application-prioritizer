"""Phase 1 validation experiment: semantic similarity vs. required skill coverage.

Compares two INDEPENDENT signals against manual reference relevance labels:
  1. Semantic similarity (Phase 0: all-MiniLM-L6-v2 + cosine similarity)
  2. Required skill coverage (Phase 1: ontology extraction + skill matching)

The signals are deliberately NOT combined into a single score.

Inputs (experiments/data/):
  resumes/*.txt, jobs/*.txt, job_requirements.json, ground_truth.csv
Outputs (experiments/results/):
  phase1_validation.csv, phase1_metrics.json, phase1_resume_skills.json, plots/*.png

Run from the project root:
  venv/Scripts/python.exe experiments/run_phase1_validation.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import ndcg_score, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from matching.embeddings import embed_texts  # noqa: E402  (Phase 0)
from matching.similarity import compute_cosine_similarity  # noqa: E402  (Phase 0)
from matching.skill_extractor import get_default_extractor  # noqa: E402  (Phase 1)
from matching.skill_matcher import match_skills  # noqa: E402  (Phase 1)

DATA = ROOT / "experiments" / "data"
RESULTS = ROOT / "experiments" / "results"
PLOTS = RESULTS / "plots"

# Plot code and the constants it shares with this script live in phase1_plots.py.
sys.path.insert(0, str(ROOT / "experiments"))
from phase1_plots import (  # noqa: E402,F401  (re-exported)
    COV_HIGH,
    COV_LOW,
    DISAGREEMENT_EXAMPLE_RESUME,
    LABEL_COLORS,
    LABEL_NAMES,
    RANKING_EXAMPLE_RESUME,
    make_plots,
)

# Pre-existing pairs where the resume's current employer is the job's company
# (designed one-to-one matches). Reported separately as a robustness check.
DESIGNED_PAIRS = {
    ("resume_A_backend", "job_01_backend"),
    ("resume_B_ml", "job_02_ml"),
    ("resume_C_frontend", "job_05_frontend"),
    ("resume_D_embedded", "job_06_embedded"),
}

BOOTSTRAP_SAMPLES = 2000
RANDOM_SEED = 42

RequiredEntry = str | list[str]


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_texts(folder: Path, pattern: str) -> dict[str, str]:
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(folder.glob(pattern))}


def job_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.lower().startswith("title:"):
            return line.split(":", 1)[1].strip()
    return fallback


def load_requirements() -> dict[str, dict]:
    data = json.loads((DATA / "job_requirements.json").read_text(encoding="utf-8"))
    ontology = get_default_extractor().ontology
    for job_id, req in data["jobs"].items():
        for entry in req["required_skills"] + req["preferred_skills"]:
            for name in entry if isinstance(entry, list) else [entry]:
                if ontology.normalize(name) is None:
                    raise ValueError(f"{job_id}: {name!r} is not in the skill ontology")
    return data["jobs"]


def load_ground_truth() -> dict[tuple, dict]:
    with open(DATA / "ground_truth.csv", encoding="utf-8", newline="") as f:
        return {
            (r["resume_id"], r["job_id"]): {
                "label": int(r["relevance_label"]),
                "reason": r["reason"],
            }
            for r in csv.DictReader(f)
        }


def resolve_required(required: Sequence[RequiredEntry], resume_skills: list[str]) -> list[str]:
    """Collapse any-of groups to one skill name each, without changing the matcher.

    A group resolves to the first member the resume has; if none, it resolves to
    a label like "PyTorch or TensorFlow" that is not in the ontology and is
    therefore reported as missing by match_skills.
    """
    ontology = get_default_extractor().ontology
    have = {s.casefold() for s in resume_skills}
    resolved: list[str] = []
    for entry in required:
        if isinstance(entry, str):
            resolved.append(entry)
            continue
        canonical = [ontology.normalize(s) or s for s in entry]
        hit = next((s for s in canonical if s.casefold() in have), None)
        resolved.append(hit if hit is not None else " or ".join(canonical))
    return resolved


# ---------------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------------
def run() -> list[dict]:
    resumes = load_texts(DATA / "resumes", "resume_*.txt")
    jobs = load_texts(DATA / "jobs", "job_*.txt")
    requirements = load_requirements()
    truth = load_ground_truth()

    missing_req = set(jobs) - set(requirements)
    if missing_req:
        raise ValueError(f"No structured requirements for: {sorted(missing_req)}")

    extractor = get_default_extractor()
    resume_skills = {rid: extractor.extract(text) for rid, text in resumes.items()}

    resume_ids, job_ids = list(resumes), list(jobs)
    resume_emb = dict(zip(resume_ids, embed_texts([resumes[r] for r in resume_ids]), strict=True))
    job_emb = dict(zip(job_ids, embed_texts([jobs[j] for j in job_ids]), strict=True))

    rows: list[dict] = []
    for rid in resume_ids:
        for jid in job_ids:
            if (rid, jid) not in truth:
                raise ValueError(f"No ground-truth label for ({rid}, {jid})")
            required = resolve_required(requirements[jid]["required_skills"], resume_skills[rid])
            result = match_skills(resume_skills[rid], required)
            rows.append(
                {
                    "resume_id": rid,
                    "job_id": jid,
                    "job_title": job_title(jobs[jid], jid),
                    "semantic_similarity": compute_cosine_similarity(resume_emb[rid], job_emb[jid]),
                    "skill_coverage": result.required_skill_coverage,
                    "matched_skills": result.matched_skills,
                    "missing_skills": result.missing_skills,
                    "ground_truth_label": truth[(rid, jid)]["label"],
                    "reason": truth[(rid, jid)]["reason"],
                }
            )

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "phase1_resume_skills.json").write_text(
        json.dumps(resume_skills, indent=2), encoding="utf-8"
    )
    return rows


def save_results_csv(rows: list[dict]) -> None:
    cols = [
        "resume_id",
        "job_id",
        "job_title",
        "semantic_similarity",
        "skill_coverage",
        "matched_skills",
        "missing_skills",
        "ground_truth_label",
    ]
    with open(RESULTS / "phase1_validation.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(
                {
                    **{c: r[c] for c in cols},
                    "semantic_similarity": f"{r['semantic_similarity']:.4f}",
                    "skill_coverage": f"{r['skill_coverage']:.4f}",
                    "matched_skills": "; ".join(r["matched_skills"]),
                    "missing_skills": "; ".join(r["missing_skills"]),
                }
            )


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def bootstrap_spearman_ci(x: np.ndarray, y: np.ndarray, rng: np.random.Generator) -> list[float]:
    stats = []
    n = len(x)
    for _ in range(BOOTSTRAP_SAMPLES):
        idx = rng.integers(0, n, n)
        if np.ptp(x[idx]) == 0 or np.ptp(y[idx]) == 0:
            continue
        stats.append(spearmanr(x[idx], y[idx]).statistic)
    return [float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))]


def tie_aware_top1(scores: np.ndarray, labels: np.ndarray) -> float:
    """Expected probability that the top-scored job has the resume's best label."""
    top = np.flatnonzero(scores == scores.max())
    return float(np.mean(labels[top] == labels.max()))


def compute_metrics(rows: list[dict]) -> dict:
    sem = np.array([r["semantic_similarity"] for r in rows])
    cov = np.array([r["skill_coverage"] for r in rows])
    lab = np.array([r["ground_truth_label"] for r in rows])
    rng = np.random.default_rng(RANDOM_SEED)

    by_label = {}
    for k in sorted(set(lab.tolist())):
        m = lab == k
        by_label[str(k)] = {
            "n": int(m.sum()),
            "semantic_mean": float(sem[m].mean()),
            "semantic_std": float(sem[m].std(ddof=1)) if m.sum() > 1 else 0.0,
            "coverage_mean": float(cov[m].mean()),
            "coverage_std": float(cov[m].std(ddof=1)) if m.sum() > 1 else 0.0,
        }

    def corr(x: np.ndarray, y: np.ndarray) -> dict:
        res = spearmanr(x, y)
        return {
            "rho": float(res.statistic),
            "p_value": float(res.pvalue),
            "bootstrap_95ci": bootstrap_spearman_ci(x, y, rng),
        }

    relevant = (lab >= 2).astype(int)
    keep = np.array([(r["resume_id"], r["job_id"]) not in DESIGNED_PAIRS for r in rows])

    # Per-resume ranking of the 10 jobs.
    ranking = {"semantic": {}, "coverage": {}, "random_expected": {}}
    within = {"semantic": [], "coverage": []}
    resume_ids = sorted({r["resume_id"] for r in rows})
    for rid in resume_ids:
        idx = [i for i, r in enumerate(rows) if r["resume_id"] == rid]
        y = lab[idx][None, :]
        for name, s in (("semantic", sem[idx]), ("coverage", cov[idx])):
            ranking[name][rid] = {
                "ndcg@3": float(ndcg_score(y, s[None, :], k=3)),
                "ndcg@10": float(ndcg_score(y, s[None, :])),
                "top1_best_label": tie_aware_top1(s, lab[idx]),
            }
            within[name].append(float(spearmanr(s, lab[idx]).statistic))
        rand = [ndcg_score(y, rng.random((1, len(idx))), k=3) for _ in range(1000)]
        rand10 = [ndcg_score(y, rng.random((1, len(idx)))) for _ in range(1000)]
        ranking["random_expected"][rid] = {
            "ndcg@3": float(np.mean(rand)),
            "ndcg@10": float(np.mean(rand10)),
        }

    def mean_of(name: str, key: str) -> float:
        return float(np.mean([v[key] for v in ranking[name].values()]))

    ranking_summary = {
        name: {k: mean_of(name, k) for k in ("ndcg@3", "ndcg@10", "top1_best_label")}
        for name in ("semantic", "coverage")
    }
    ranking_summary["random_expected"] = {
        k: mean_of("random_expected", k) for k in ("ndcg@3", "ndcg@10")
    }

    q33, q67 = np.percentile(sem, [100 / 3, 200 / 3])

    return {
        "n_resumes": len(resume_ids),
        "n_jobs": len({r["job_id"] for r in rows}),
        "n_pairs": len(rows),
        "label_distribution": {str(k): int((lab == k).sum()) for k in range(4)},
        "means_by_label": by_label,
        "spearman_semantic_vs_label": corr(sem, lab),
        "spearman_coverage_vs_label": corr(cov, lab),
        "spearman_semantic_vs_coverage": corr(sem, cov),
        "spearman_excluding_designed_pairs": {
            "n_pairs": int(keep.sum()),
            "semantic_vs_label": float(spearmanr(sem[keep], lab[keep]).statistic),
            "coverage_vs_label": float(spearmanr(cov[keep], lab[keep]).statistic),
            "semantic_vs_coverage": float(spearmanr(sem[keep], cov[keep]).statistic),
        },
        "within_resume_spearman_mean": {k: float(np.mean(v)) for k, v in within.items()},
        "within_resume_spearman": {
            k: dict(zip(resume_ids, v, strict=True)) for k, v in within.items()
        },
        "roc_auc_relevant_label_ge2": {
            "semantic": float(roc_auc_score(relevant, sem)),
            "coverage": float(roc_auc_score(relevant, cov)),
        },
        "ranking_per_resume": ranking,
        "ranking_mean": ranking_summary,
        "thresholds": {
            "semantic_q33": float(q33),
            "semantic_q67": float(q67),
            "coverage_high": COV_HIGH,
            "coverage_low": COV_LOW,
        },
    }


def categorize(rows: list[dict], thresholds: dict) -> dict[str, list[dict]]:
    q33, q67 = thresholds["semantic_q33"], thresholds["semantic_q67"]

    def band(s: float) -> str:
        return "high" if s >= q67 else ("low" if s < q33 else "moderate")

    cats = {
        "A_high_sem_low_cov": [],
        "B_moderate_sem_high_cov": [],
        "B2_low_sem_high_cov": [],
        "C_high_sem_high_cov": [],
        "D_low_sem_low_cov": [],
    }
    for r in rows:
        b, c = band(r["semantic_similarity"]), r["skill_coverage"]
        if b == "high" and c <= COV_LOW:
            cats["A_high_sem_low_cov"].append(r)
        elif b == "moderate" and c >= COV_HIGH:
            cats["B_moderate_sem_high_cov"].append(r)
        elif b == "low" and c >= COV_HIGH:
            cats["B2_low_sem_high_cov"].append(r)
        elif b == "high" and c >= COV_HIGH:
            cats["C_high_sem_high_cov"].append(r)
        elif b == "low" and c <= COV_LOW:
            cats["D_low_sem_low_cov"].append(r)
    for v in cats.values():
        v.sort(key=lambda r: -r["semantic_similarity"])
    return cats


# ---------------------------------------------------------------------------
def main() -> None:
    rows = run()
    save_results_csv(rows)
    metrics = compute_metrics(rows)
    cats = categorize(rows, metrics["thresholds"])
    metrics["disagreement_categories"] = {
        k: [
            {
                "resume_id": r["resume_id"],
                "job_id": r["job_id"],
                "semantic_similarity": round(r["semantic_similarity"], 4),
                "skill_coverage": round(r["skill_coverage"], 4),
                "ground_truth_label": r["ground_truth_label"],
                "matched": r["matched_skills"],
                "missing": r["missing_skills"],
            }
            for r in v
        ]
        for k, v in cats.items()
    }
    (RESULTS / "phase1_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    make_plots(rows, metrics)

    print(
        f"Pairs: {metrics['n_pairs']}  ({metrics['n_resumes']} resumes x {metrics['n_jobs']} jobs)"
    )
    for name in ("semantic", "coverage"):
        c = metrics[f"spearman_{name}_vs_label"]
        print(
            f"Spearman {name:8s} vs label: rho={c['rho']:.3f}  p={c['p_value']:.2g}  "
            f"95% bootstrap CI={c['bootstrap_95ci'][0]:.2f}..{c['bootstrap_95ci'][1]:.2f}"
        )
    print(
        f"Spearman semantic vs coverage: rho={metrics['spearman_semantic_vs_coverage']['rho']:.3f}"
    )
    print("Excluding designed pairs:", metrics["spearman_excluding_designed_pairs"])
    print("Ranking mean:", json.dumps(metrics["ranking_mean"], indent=1))
    print("Within-resume Spearman mean:", metrics["within_resume_spearman_mean"])
    print("ROC AUC (label>=2):", metrics["roc_auc_relevant_label_ge2"])
    print("Means by label:", json.dumps(metrics["means_by_label"], indent=1))
    print("Thresholds:", metrics["thresholds"])
    for k, v in cats.items():
        print(f"\n{k} ({len(v)})")
        for r in v:
            print(
                f"  {r['resume_id']:18s} {r['job_id']:20s} sem={r['semantic_similarity']:.3f} "
                f"cov={r['skill_coverage']:.2f} label={r['ground_truth_label']}  "
                f"missing={r['missing_skills']}"
            )


if __name__ == "__main__":
    main()
