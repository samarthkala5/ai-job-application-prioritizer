"""Figures for the Phase 1 validation experiment (run_phase1_validation.py).

Split out of run_phase1_validation.py to keep each script small. The
constants below are shared with that script, which re-exports them.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PLOTS = Path(__file__).resolve().parent / "results" / "plots"

# Disagreement category thresholds.
# Cosine similarity has no absolute scale, so semantic bands are dataset terciles.
# Coverage is a proportion, so fixed bands are used.
COV_HIGH = 0.60
COV_LOW = 0.30

# Resumes used for the example figures (chosen for illustration only;
# all metrics use every pair).
RANKING_EXAMPLE_RESUME = "resume_E_general"
DISAGREEMENT_EXAMPLE_RESUME = "resume_B_ml"

LABEL_NAMES = {0: "0 Not relevant", 1: "1 Weak", 2: "2 Partial", 3: "3 Strong"}
LABEL_COLORS = {0: "#b0b0b0", 1: "#f2a65a", 2: "#5b9bd5", 3: "#2e7d32"}


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------
def _style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 200,
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "legend.frameon": False,
        }
    )


def _short(job_id: str) -> str:
    return job_id.replace("job_", "")


def _resume_short(rid: str) -> str:
    return rid.replace("resume_", "")


def plot_by_label(
    rows: list[dict], key: str, ylabel: str, title: str, fname: str, rho: float
) -> None:
    rng = np.random.default_rng(0)
    labels = [0, 1, 2, 3]
    data = [[r[key] for r in rows if r["ground_truth_label"] == k] for k in labels]
    fig, ax = plt.subplots(figsize=(7, 4.8))
    bp = ax.boxplot(
        data,
        positions=labels,
        widths=0.5,
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "black"},
    )
    for patch, k in zip(bp["boxes"], labels, strict=True):
        patch.set_facecolor(LABEL_COLORS[k])
        patch.set_alpha(0.35)
    for k, d in zip(labels, data, strict=True):
        ax.scatter(
            k + rng.uniform(-0.12, 0.12, len(d)),
            d,
            color=LABEL_COLORS[k],
            edgecolor="black",
            linewidth=0.5,
            s=36,
            zorder=3,
        )
        ax.scatter([k], [np.mean(d)], marker="D", color="white", edgecolor="black", s=50, zorder=4)
    ax.set_xticks(
        labels, [f"{LABEL_NAMES[k]}\n(n={len(d)})" for k, d in zip(labels, data, strict=True)]
    )
    ax.set_xlabel("Reference relevance label")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.text(
        0.02,
        0.97,
        f"Spearman ρ = {rho:.2f}   (◇ = mean)",
        transform=ax.transAxes,
        va="top",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(PLOTS / fname)
    plt.close(fig)


def plot_scatter(rows: list[dict], thresholds: dict, rho: float) -> None:
    fig, ax = plt.subplots(figsize=(8, 6))
    for k in (0, 1, 2, 3):
        pts = [r for r in rows if r["ground_truth_label"] == k]
        ax.scatter(
            [r["semantic_similarity"] for r in pts],
            [r["skill_coverage"] for r in pts],
            color=LABEL_COLORS[k],
            edgecolor="black",
            linewidth=0.5,
            s=60,
            label=LABEL_NAMES[k],
            zorder=3,
        )
    ax.axvline(thresholds["semantic_q67"], color="grey", ls="--", lw=1)
    ax.axvline(thresholds["semantic_q33"], color="grey", ls=":", lw=1)
    ax.axhline(COV_HIGH, color="grey", ls="--", lw=1)
    ax.axhline(COV_LOW, color="grey", ls=":", lw=1)
    ax.text(thresholds["semantic_q67"], 1.04, " high-sem tercile →", fontsize=9, color="grey")
    ax.text(
        min(r["semantic_similarity"] for r in rows),
        COV_HIGH + 0.01,
        f"coverage ≥ {COV_HIGH:.2f}",
        fontsize=9,
        color="grey",
    )
    ax.text(
        min(r["semantic_similarity"] for r in rows),
        COV_LOW + 0.01,
        f"coverage ≤ {COV_LOW:.2f}",
        fontsize=9,
        color="grey",
    )
    # Annotate the most disagreeing pairs (largest rank difference).
    sem = np.array([r["semantic_similarity"] for r in rows])
    cov = np.array([r["skill_coverage"] for r in rows])
    from scipy.stats import rankdata

    diff = np.abs(rankdata(sem) / len(sem) - rankdata(cov) / len(cov))
    for i in np.argsort(-diff)[:5]:
        r = rows[i]
        ax.annotate(
            f"{_resume_short(r['resume_id'])} × {_short(r['job_id'])}",
            (r["semantic_similarity"], r["skill_coverage"]),
            xytext=(6, 4),
            textcoords="offset points",
            fontsize=8.5,
        )
    ax.set_xlabel("Semantic similarity (Phase 0, cosine)")
    ax.set_ylabel("Required skill coverage (Phase 1)")
    ax.set_ylim(-0.05, 1.1)
    ax.set_title(f"Two signals per resume × job pair (Spearman ρ = {rho:.2f})")
    ax.legend(title="Reference label", loc="lower right")
    fig.tight_layout()
    fig.savefig(PLOTS / "3_semantic_vs_coverage.png")
    plt.close(fig)


def plot_ranking_example(rows: list[dict], rid: str) -> None:
    pts = sorted([r for r in rows if r["resume_id"] == rid], key=lambda r: r["semantic_similarity"])
    fig, ax = plt.subplots(figsize=(9, 6))
    y = np.arange(len(pts))
    ax.barh(
        y,
        [r["semantic_similarity"] for r in pts],
        color=[LABEL_COLORS[r["ground_truth_label"]] for r in pts],
        edgecolor="black",
        linewidth=0.5,
    )
    for i, r in enumerate(pts):
        ax.text(
            r["semantic_similarity"] + 0.005,
            i,
            f"{r['semantic_similarity']:.2f}   coverage {r['skill_coverage']:.2f}",
            va="center",
            fontsize=9,
        )
    ax.set_yticks(y, [f"#{len(pts) - i}  {r['job_title']}" for i, r in enumerate(pts)])
    ax.set_xlabel("Semantic similarity (Phase 0 ranking signal)")
    ax.set_xlim(0, max(r["semantic_similarity"] for r in pts) * 1.45)
    ax.set_title(f"Phase 0 job ranking for resume {_resume_short(rid)}")
    handles = [plt.Rectangle((0, 0), 1, 1, color=LABEL_COLORS[k]) for k in (0, 1, 2, 3)]
    ax.legend(
        handles,
        [LABEL_NAMES[k] for k in (0, 1, 2, 3)],
        title="Bar colour = reference label",
        loc="upper center",
        bbox_to_anchor=(0.4, -0.13),
        ncol=4,
        fontsize=9,
    )
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(PLOTS / "4_ranking_example.png")
    plt.close(fig)


def plot_disagreement_example(rows: list[dict], rid: str) -> None:
    pts = sorted(
        [r for r in rows if r["resume_id"] == rid],
        key=lambda r: (r["ground_truth_label"], r["semantic_similarity"]),
    )
    y = np.arange(len(pts))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 5.4), sharey=True)
    colors = [LABEL_COLORS[r["ground_truth_label"]] for r in pts]
    a1.barh(
        y, [r["semantic_similarity"] for r in pts], color=colors, edgecolor="black", linewidth=0.5
    )
    a2.barh(y, [r["skill_coverage"] for r in pts], color=colors, edgecolor="black", linewidth=0.5)
    for i, r in enumerate(pts):
        a1.text(
            r["semantic_similarity"] + 0.005,
            i,
            f"{r['semantic_similarity']:.2f}",
            va="center",
            fontsize=9,
        )
        n_req = len(r["matched_skills"]) + len(r["missing_skills"])
        a2.text(
            r["skill_coverage"] + 0.01,
            i,
            f"{len(r['matched_skills'])}/{n_req}",
            va="center",
            fontsize=9,
        )
    a1.set_yticks(y, [f"{r['job_title']}  [label {r['ground_truth_label']}]" for r in pts])
    a1.set_xlabel("Semantic similarity")
    a2.set_xlabel("Required skill coverage (matched / required)")
    a1.set_xlim(0, max(r["semantic_similarity"] for r in pts) * 1.2)
    a2.set_xlim(0, 1.15)
    a1.set_title("Phase 0: semantic similarity")
    a2.set_title("Phase 1: required skill coverage")
    for ax in (a1, a2):
        ax.grid(axis="y", visible=False)
    fig.suptitle(
        f"Same resume, two signals: {_resume_short(rid)} (jobs ordered by reference label)",
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(PLOTS / "5_disagreement_example.png")
    plt.close(fig)


def make_plots(rows: list[dict], metrics: dict) -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    _style()
    plot_by_label(
        rows,
        "semantic_similarity",
        "Semantic similarity (cosine)",
        "Phase 0 semantic similarity vs. reference relevance",
        "1_semantic_vs_label.png",
        metrics["spearman_semantic_vs_label"]["rho"],
    )
    plot_by_label(
        rows,
        "skill_coverage",
        "Required skill coverage",
        "Phase 1 required skill coverage vs. reference relevance",
        "2_coverage_vs_label.png",
        metrics["spearman_coverage_vs_label"]["rho"],
    )
    plot_scatter(rows, metrics["thresholds"], metrics["spearman_semantic_vs_coverage"]["rho"])
    plot_ranking_example(rows, RANKING_EXAMPLE_RESUME)
    plot_disagreement_example(rows, DISAGREEMENT_EXAMPLE_RESUME)
