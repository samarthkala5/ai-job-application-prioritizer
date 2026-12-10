"""Rank today's remote jobs against a resume from the command line.

Built for AI agents and scripts: no UI, deterministic, JSON on request.

    python scripts/prioritize.py --resume resume.pdf
    python scripts/prioritize.py --resume resume.txt --json --top 12
    python scripts/prioritize.py --resume resume.docx --offline

Pipeline: live listings (Arbeitnow, Remotive, Jobicy; saved snapshot when the
boards are down) -> TF-IDF recall -> screening -> SBERT meaning + skill
overlap -> fused score -> Tier 1/2/3. Same resume + same feed = same output.
The resume is read locally and never sent anywhere.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.parsers.docx_parser import parse_docx  # noqa: E402
from backend.parsers.pdf_parser import parse_pdf  # noqa: E402
from jobfeed.live_fetcher import fetch_live_jobs, load_snapshot  # noqa: E402
from jobfeed.schema import JobPosting  # noqa: E402

LEARN_SEARCH = "https://www.google.com/search?q="
MIN_RESUME_CHARS = 40


def read_resume(path: Path) -> str:
    """Text of a .pdf, .docx, .txt or .md resume. Raises ValueError if unreadable."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text = parse_pdf(str(path))
    elif suffix == ".docx":
        text = parse_docx(str(path))
    elif suffix in (".txt", ".md", ""):
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported file type {suffix!r}. Use PDF, DOCX or TXT.")
    text = (text or "").strip()
    if len(text) < MIN_RESUME_CHARS:
        raise ValueError(
            "The resume has almost no readable text. If it is a scanned PDF, save it as text first."
        )
    return text


def load_jobs(offline: bool) -> tuple[list[JobPosting], dict[str, Any]]:
    """Live jobs, or the bundled snapshot with --offline. Never raises."""
    if offline:
        jobs = load_snapshot()
        return jobs, {"source": "snapshot", "fetched_at": "", "warning": None}
    feed = fetch_live_jobs()
    return list(feed.jobs), {
        "source": feed.source,
        "fetched_at": feed.fetched_at,
        "warning": feed.warning,
        "per_source": feed.per_source,
    }


def learn_url(skill: str) -> str:
    from urllib.parse import quote_plus

    return LEARN_SEARCH + quote_plus(f"Learn {skill} fast")


def _round(value: Any, digits: int = 3) -> float | None:
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def to_record(rank: int, job: dict[str, Any]) -> dict[str, Any]:
    """The fields an agent needs to explain one ranked job."""
    missing = [str(s) for s in job.get("missing_skills") or []]
    return {
        "rank": rank,
        "tier": job.get("tier"),
        "tier_label": job.get("tier_label"),
        "title": job.get("title"),
        "company": job.get("company"),
        "url": job.get("url"),
        "source": job.get("source"),
        "score": _round(job.get("hybrid_score")),
        "parts": {
            "skill_overlap": _round(job.get("skill_overlap")),
            "semantic": _round(job.get("semantic_score")),
            "experience": _round(job.get("experience_alignment")),
            "title_match": _round(job.get("title_match")),
        },
        "matched_skills": [str(s) for s in job.get("matched_skills") or []],
        "missing_skills": [{"skill": s, "learn": learn_url(s)} for s in missing],
        "effort_chance": job.get("effort_chance") or [],
    }


def prioritize(resume_text: str, jobs: list[JobPosting], top: int) -> dict[str, Any]:
    from jobfeed.funnel import run_funnel
    from jobfeed.insights import skill_payoff

    results, stats = run_funnel(resume_text, jobs, k=top)
    payoff = skill_payoff(results)
    return {
        "stats": {
            "scanned": stats.get("raw_count", len(jobs)),
            "passed_screening": stats.get("stage4_count"),
            "shortlisted": len(results),
            "tier_counts": {str(k): v for k, v in (stats.get("tier_counts") or {}).items()},
        },
        "jobs": [to_record(i, r) for i, r in enumerate(results, 1)],
        "best_skills_to_learn": [
            {
                "skill": p["skill"],
                "jobs_asking": p["jobs"],
                "moves_up_a_tier": p["upgrades"],
                "effort_weeks": p.get("effort_weeks"),
                "learn": learn_url(p["skill"]),
            }
            for p in payoff
        ],
        "note": "Scores rank jobs for this resume. They are not hiring odds.",
    }


def render_text(report: dict[str, Any]) -> str:
    s = report["stats"]
    lines = [
        f"Scanned {s['scanned']} listings, {s['passed_screening']} passed screening, "
        f"{s['shortlisted']} shortlisted.",
        "",
    ]
    for job in report["jobs"]:
        lines.append(
            f"{job['rank']:>2}. [Tier {job['tier']}] {job['title']} at {job['company']}"
            f"  score {job['score']}"
        )
        if job["matched_skills"]:
            lines.append(f"    have: {', '.join(job['matched_skills'])}")
        if job["missing_skills"]:
            lines.append(f"    missing: {', '.join(m['skill'] for m in job['missing_skills'])}")
        lines.append(f"    {job['url']}")
    if report["best_skills_to_learn"]:
        best = report["best_skills_to_learn"][0]
        lines += ["", f"Best skill to learn next: {best['skill']} ({best['learn']})"]
    lines += ["", report["note"]]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--resume", required=True, type=Path, help="PDF, DOCX or TXT resume")
    parser.add_argument("--top", type=int, default=12, help="jobs to return (default 12)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument(
        "--offline", action="store_true", help="rank the bundled snapshot, no network"
    )
    args = parser.parse_args(argv)

    try:
        resume_text = read_resume(args.resume)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    # Library progress messages (model loading) go to stderr, so --json
    # output on stdout stays machine-readable.
    with contextlib.redirect_stdout(sys.stderr):
        jobs, feed = load_jobs(args.offline)
        if not jobs:
            print("error: no job listings available (boards down, no snapshot)")
            return 3
        report = prioritize(resume_text, jobs, max(1, args.top))
    report["feed"] = feed
    print(json.dumps(report, indent=2, default=str) if args.json else render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
