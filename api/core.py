"""Glue between HTTP requests and the existing ranking functions.

`rank_shortlist` follows the Streamlit wizard (frontend/ui_wizard.py:
_final_resume, _plan, run_ranking). Those read st.session_state, so their
steps are repeated here with the same calls in the same order.
tests/test_api_parity.py runs the real wizard and compares the two results.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(REPO_ROOT), str(REPO_ROOT / "frontend")):  # frontend/ uses flat imports
    if _p not in sys.path:
        sys.path.insert(0, _p)

import streamlit.runtime.caching.cache_data_api  # noqa: E402

# Streamlit warns when cached functions are defined outside `streamlit run`. Its
# logger exists only after the import above, so the level is set here.
logging.getLogger(streamlit.runtime.caching.cache_data_api.__name__).setLevel(logging.ERROR)

import ui_feed  # noqa: E402
from samples import SAMPLE_RESUMES  # noqa: E402
from ui_common import (  # noqa: E402
    JOB_TYPES,
    MIN_RESUME_CHARS,
    REGIONS,
    SHORTLIST_SIZE,
    TRACK_STATUSES,
    _source_name,
    learn_url,
)
from ui_tracker import (  # noqa: E402,F401  (re-exported for api.main)
    tracker_csv,
    tracker_from_csv,
    tracker_metrics,
)
from ui_views import build_csv, build_views  # noqa: E402,F401

from jobfeed.categories import BY_SLUG, CATEGORIES, TECH_SLUGS, categorize  # noqa: E402
from jobfeed.filters import is_probably_english  # noqa: E402
from jobfeed.funnel import WEIGHTS, run_funnel  # noqa: E402
from jobfeed.insights import rank_by_meaning, skill_payoff, time_saved  # noqa: E402
from scripts import prioritize as cli  # noqa: E402

MAX_RESUME_CHARS = 100_000
# Remotive advises at most four fetches a day. Fallback results are retried sooner.
DEFAULT_FEED_TTL = 6 * 60 * 60
FALLBACK_TTL = 15 * 60

_feed_lock = threading.Lock()
_feed_cache: tuple[float, dict] | None = None


class ResumeError(ValueError):
    """The resume cannot be ranked; the message is safe to show to the user."""


def offline() -> bool:
    return os.environ.get("PRIORITIZER_FEED", "").lower() == "snapshot"


def _ttl(feed: dict) -> float:
    if feed.get("source") != "live":
        return FALLBACK_TTL
    try:
        return max(0.0, float(os.environ.get("PRIORITIZER_FEED_TTL", DEFAULT_FEED_TTL)))
    except ValueError:
        return DEFAULT_FEED_TTL


def get_feed() -> dict:
    """The feed the Streamlit app loads (same function, our own cache)."""
    global _feed_cache
    with _feed_lock:
        now = time.monotonic()
        if _feed_cache is None or now >= _feed_cache[0]:
            feed = ui_feed.load_feed.__wrapped__()
            _feed_cache = (now + _ttl(feed), feed)
        return _feed_cache[1]


def clear_feed_cache() -> None:
    global _feed_cache
    with _feed_lock:
        _feed_cache = None


def _categories(jobs: list[dict]) -> dict[str, str]:
    return {str(j.get("id")): categorize(j).slug for j in jobs}


def _feed_summary(feed: dict) -> dict:
    return {
        "source": feed.get("source"),
        "fetched_at": feed.get("fetched_at"),
        "warning": feed.get("warning"),
        "per_source": feed.get("per_source") or {},
        "count": len(feed.get("jobs") or []),
    }


def meta() -> dict:
    feed = get_feed()
    cats = _categories(feed.get("jobs") or [])
    counts: dict[str, int] = {}
    for slug in cats.values():
        counts[slug] = counts.get(slug, 0) + 1
    return {
        "offline": offline(),
        "feed": _feed_summary(feed),
        "lanes": [
            {
                "slug": c.slug,
                "name": c.name,
                "technical": c.slug in TECH_SLUGS,
                "count": counts.get(c.slug, 0),
            }
            for c in CATEGORIES
        ],
        "skills": ui_feed.ontology_skills.__wrapped__(),
        "job_types": list(JOB_TYPES),
        "regions": list(REGIONS),
        "statuses": list(TRACK_STATUSES),
        "weights": WEIGHTS,
        "samples": SAMPLE_RESUMES,
    }


def parse_resume(data: bytes, kind: str) -> str:
    """Text of an uploaded PDF or DOCX, with the Streamlit app's error messages."""
    upload = SimpleNamespace(name=f"resume.{kind}", getvalue=lambda: data)
    text, error = ui_feed._read_upload(upload)
    if error:
        raise ResumeError(error)
    return text


def clean_resume(text: str) -> str:
    text = (text or "").strip()
    if not text:
        raise ResumeError("Add your resume first. Upload a PDF or DOCX, or paste the text.")
    if len(text) < MIN_RESUME_CHARS:
        raise ResumeError(
            "That is too short to rank against. Paste the full resume, skills section included."
        )
    if len(text) > MAX_RESUME_CHARS:
        raise ResumeError("That is too long to be a resume. Paste only the resume text.")
    return text


def profile(text: str) -> dict:
    return ui_feed.read_profile.__wrapped__(clean_resume(text))


def _final_resume(text: str, title: str, detected_title: str, extra_skills: list[str]) -> str:
    """The resume plus the user's confirmations, as ui_wizard._final_resume builds it."""
    title = (title or "").strip()
    if title and title != (detected_title or ""):
        text = f"{title}\n{text}"
    if extra_skills:
        text = f"{text}\nAdditional skills: {', '.join(extra_skills)}"
    return text


def rank_shortlist(
    resume_text: str,
    lanes: list[str] | None,
    job_type: str,
    region: str,
    title: str | None,
    add_skills: list[str],
) -> dict:
    """What the Streamlit wizard shows on step 4 for the same choices."""
    text = clean_resume(resume_text)
    detected = ui_feed.read_profile.__wrapped__(text)
    if lanes is None:
        lanes = detected["lanes"] or ["software"]
    resume = _final_resume(
        text, detected["title"] if title is None else title, detected["title"], add_skills
    )

    feed = get_feed()
    jobs = feed.get("jobs") or []
    cats = _categories(jobs)
    wanted_lanes = set(lanes)
    in_lanes = [j for j in jobs if cats.get(str(j.get("id"))) in wanted_lanes]
    kept = ui_feed.apply_preferences(in_lanes, job_type, region)
    tech_ids = {str(j.get("id")) for j in kept if cats.get(str(j.get("id"))) in TECH_SLUGS}
    # Same arguments as ui_wizard._plan, which reads "description" (not
    # "description_text"), so these listings are screened on their title.
    other_ids = {
        str(j.get("id"))
        for j in kept
        if cats.get(str(j.get("id"))) not in TECH_SLUGS
        and is_probably_english(str(j.get("title") or ""), str(j.get("description") or ""))
    }

    results: list[dict] = []
    stats: dict = {}
    other: list[dict] = []
    if tech_ids:
        postings = [ui_feed._job_from_dict(j) for j in jobs if str(j.get("id")) in tech_ids]
        results, stats = run_funnel(resume, postings, k=SHORTLIST_SIZE)
    if other_ids:
        subset = [j for j in jobs if str(j.get("id")) in other_ids]
        other = rank_by_meaning(resume, subset, k=10)

    def lane_name(job_id: str) -> str:
        return BY_SLUG.get(cats.get(job_id, "other"), BY_SLUG["other"]).name

    for item in other:
        item["lane"] = lane_name(item["id"])
    all_views = build_views(results)
    views = [v for v in all_views if v["skill_overlap"] > 0]
    for view in views:
        view["lane"] = lane_name(view["id"])
        view["source_name"] = _source_name(view["source"])

    skills = {s for v in views for s in v["matched"] + v["missing"]}
    payoff = skill_payoff(results)
    skills.update(p["skill"] for p in payoff)
    return {
        "views": views,
        "other": other,
        "stats": stats,
        "tier_counts": {str(t): sum(1 for v in views if v["tier"] == t) for t in (1, 2, 3)},
        "payoff": payoff,
        "saved": time_saved(len(jobs), len(views) + len(other)),
        "lanes": [BY_SLUG[s].name for s in lanes if s in BY_SLUG],
        "hidden_zero": len(all_views) - len(views),
        "pool": len(jobs),
        "in_lanes": len(in_lanes),
        "kept": len(kept),
        "tech_pool": len(tech_ids),
        "learn": {s: learn_url(s) for s in sorted(skills)},
        "feed": _feed_summary(feed),
    }


def rank_like_cli(resume_text: str, top: int) -> dict[str, Any]:
    """The JSON report of `scripts/prioritize.py --json` (add --offline when offline)."""
    text = clean_resume(resume_text)
    if offline():
        jobs, feed = cli.load_jobs(True)
    else:  # reuse the cached feed instead of fetching the boards on every request
        current = get_feed()
        jobs = [ui_feed._job_from_dict(j) for j in current.get("jobs") or []]
        feed = {k: v for k, v in _feed_summary(current).items() if k != "count"}
    report = cli.prioritize(text, jobs, max(1, top))
    report["feed"] = feed
    return report
