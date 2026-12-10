"""Job feed loading, caching, preference filters and cached ranking calls."""

from __future__ import annotations

import io
import json
import os
from dataclasses import asdict, fields, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st
from samples import SAMPLE_RESUMES
from streamlit.runtime.uploaded_file_manager import UploadedFile
from ui_common import (
    SHORTLIST_SIZE,
    SNAPSHOT_PATH,
    _esc,
    _source_name,
    log,
)

from backend.parsers.docx_parser import parse_docx
from backend.parsers.pdf_parser import parse_pdf
from jobfeed.schema import JobPosting

_JOB_FIELDS = {f.name: f.type for f in fields(JobPosting)}


def _job_to_dict(job: Any) -> dict:
    if is_dataclass(job):
        return asdict(job)
    if isinstance(job, dict):
        return dict(job)
    return {name: getattr(job, name, None) for name in _JOB_FIELDS}


def _job_from_dict(item: dict) -> JobPosting:
    values = {}
    for name in _JOB_FIELDS:
        raw = item.get(name)
        if name in ("remote", "description_is_truncated"):
            values[name] = bool(raw)
        else:
            values[name] = "" if raw is None else raw
    return JobPosting(**values)


def _newest_fetched_at(items: list[dict]) -> str:
    stamps = [str(i.get("fetched_at") or "") for i in items if i.get("fetched_at")]
    return max(stamps) if stamps else ""


def _human_date(iso_value: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return "an earlier fetch"
    # Same local clock as feed_status_line, so the warning and the status
    # line never show two different dates for one snapshot.
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone()
    return f"{dt.day} {dt.strftime('%b %Y, %H:%M')}"


def _snapshot_feed(reason: str | None = None) -> dict:
    """Read the saved snapshot. Used when live_fetcher is missing or fails."""
    try:
        raw = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        items = raw.get("jobs", []) if isinstance(raw, dict) else raw
        items = [i for i in items if isinstance(i, dict)]
    except (OSError, ValueError):
        return {
            "jobs": [],
            "source": "empty",
            "fetched_at": "",
            "warning": "We couldn't reach the job boards and there is no saved copy, "
            "so there is nothing to rank right now. Try again in a few minutes.",
            "per_source": {},
        }
    per_source: dict[str, int] = {}
    for item in items:
        key = str(item.get("source") or "unknown")
        per_source[key] = per_source.get(key, 0) + 1
    fetched_at = _newest_fetched_at(items)
    warning = f"Showing cached snapshot from {_human_date(fetched_at)}."
    if reason:
        warning = f"{warning} {reason}"
    return {
        "jobs": items,
        "source": "snapshot",
        "fetched_at": fetched_at,
        "warning": warning,
        "per_source": per_source,
    }


@st.cache_data(ttl=900, show_spinner=False)
def load_feed() -> dict:
    """Fetch live jobs (cached 15 min) and return a plain, picklable dict."""
    if os.environ.get("PRIORITIZER_FEED", "").lower() == "snapshot":
        return _snapshot_feed()
    try:
        from jobfeed.live_fetcher import fetch_live_jobs
    except ImportError:
        return _snapshot_feed()
    try:
        feed = fetch_live_jobs()
    except Exception:  # the fetcher should never raise, but the demo must not crash
        log.exception("fetch_live_jobs failed")
        return _snapshot_feed("The live job boards did not answer.")
    return {
        "jobs": [_job_to_dict(j) for j in (getattr(feed, "jobs", None) or [])],
        "source": getattr(feed, "source", "live") or "live",
        "fetched_at": getattr(feed, "fetched_at", "") or "",
        "warning": getattr(feed, "warning", None),
        "per_source": dict(getattr(feed, "per_source", {}) or {}),
    }


def feed_stats(feed: dict) -> dict:
    """Numbers for the stats strip, read from the real feed object."""
    count = len(feed.get("jobs") or [])
    names = [_source_name(k) for k, n in (feed.get("per_source") or {}).items() if n]
    when, when_label = "n/a", "last update"
    try:
        dt = datetime.fromisoformat(str(feed.get("fetched_at")).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local = dt.astimezone()
        if local.date() == datetime.now().astimezone().date():
            when, when_label = local.strftime("%H:%M"), "updated today"
        else:
            when, when_label = (
                f"{local.day} {local.strftime('%b')}",
                f"updated {local.strftime('%H:%M')}",
            )
    except (TypeError, ValueError):
        pass
    return {
        "count": count,
        "kind": "live jobs" if feed.get("source") == "live" else "saved jobs",
        "sources": len(names),
        "source_names": " and ".join(names) if names else "no source",
        "when": when,
        "when_label": when_label,
    }


def stats_strip_html(feed: dict) -> str:
    """Big numerals under the headline, e.g. 181 live jobs / 2 sources / 14:02."""
    s = feed_stats(feed)
    sources_label = "source" if s["sources"] == 1 else "sources"
    return (
        '<div class="jp-stats" aria-label="Job feed status">'
        f'<div class="jp-stat"><span class="n">{s["count"]}</span><span '
        f'class="l">{_esc(s["kind"])}</span></div>'
        f'<div class="jp-stat" title="{_esc(s["source_names"])}"><span class="n '
        f'plain">{s["sources"]}</span>'
        f'<span class="l">{sources_label}</span></div>'
        f'<div class="jp-stat"><span class="n plain">{_esc(s["when"])}</span><span '
        f'class="l">{_esc(s["when_label"])}</span></div>'
        "</div>"
    )


@st.cache_data(show_spinner=False, max_entries=32)
def rank_jobs(resume_text: str, feed_key: str) -> tuple[list[dict], dict]:
    """Run the funnel once per (resume, feed) pair."""
    from jobfeed.funnel import run_funnel

    feed = load_feed()
    jobs = [_job_from_dict(item) for item in feed.get("jobs") or []]
    results, stats = run_funnel(resume_text, jobs, k=SHORTLIST_SIZE)
    return list(results or []), dict(stats or {})


def _use_sample() -> None:
    choice = st.session_state.get("sample_choice")
    if choice in SAMPLE_RESUMES:
        st.session_state["resume_text"] = SAMPLE_RESUMES[choice].strip()
        label = choice if choice[:2].isupper() else choice.lower()
        st.session_state["resume_origin"] = f"the {label} sample"


def _read_upload(uploaded: UploadedFile) -> tuple[str, str | None]:
    """Return (text, error message)."""
    try:
        data = uploaded.getvalue()
        suffix = Path(uploaded.name).suffix.lower()
        if suffix == ".pdf":
            text = parse_pdf(io.BytesIO(data))
        elif suffix == ".docx":
            text = parse_docx(io.BytesIO(data))
        else:
            return "", "That file type isn't supported. Upload a PDF or DOCX."
    except Exception:
        log.exception("resume parse failed")
        return "", (
            "We couldn't read that file. It may be damaged or password protected. "
            "Paste the text into the box instead."
        )
    if not text or not text.strip():
        return "", (
            "That file has no readable text. It is probably a scanned image. "
            "Paste the text into the box instead."
        )
    return text, None


def _feed_key(feed: dict) -> str:
    return f"{feed.get('source')}|{feed.get('fetched_at')}|{len(feed.get('jobs') or [])}"


@st.cache_data(show_spinner=False, max_entries=8)
def categorized_feed(feed_key: str) -> dict:
    """Category slug per job id, plus counts, for the current feed."""
    from jobfeed.categories import CATEGORIES, OTHER, categorize

    feed = load_feed()
    by_id: dict[str, str] = {}
    counts = {c.slug: 0 for c in CATEGORIES}
    counts[OTHER.slug] = 0
    for job in feed.get("jobs") or []:
        slug = categorize(job).slug
        by_id[str(job.get("id"))] = slug
        counts[slug] += 1
    return {"by_id": by_id, "counts": counts}


def _jobs_in_lanes(feed: dict, lanes: list[str]) -> list[dict]:
    cats = categorized_feed(_feed_key(feed))["by_id"]
    wanted = set(lanes)
    return [j for j in feed.get("jobs") or [] if cats.get(str(j.get("id"))) in wanted]


_REGION_WORDS = {
    "Worldwide-friendly": ("worldwide", "anywhere", "global", "remote"),
    "Europe": (
        "europe",
        "emea",
        "germany",
        "deutschland",
        "berlin",
        "munich",
        "münchen",
        "hamburg",
        "france",
        "paris",
        "spain",
        "netherlands",
        "amsterdam",
        "austria",
        "switzerland",
        "poland",
        "portugal",
        "italy",
        "sweden",
        "denmark",
        "ireland",
        "belgium",
        "cet",
        "eu",
    ),
    "UK": ("uk", "united kingdom", "london", "england", "scotland", "britain"),
    "USA and Americas": (
        "usa",
        "us",
        "united states",
        "america",
        "americas",
        "canada",
        "latam",
        "mexico",
        "brazil",
        "new york",
        "california",
        "est",
        "pst",
    ),
    "India and Asia": (
        "india",
        "asia",
        "apac",
        "bangalore",
        "bengaluru",
        "mumbai",
        "pune",
        "delhi",
        "hyderabad",
        "singapore",
        "philippines",
        "japan",
    ),
}


_TYPE_WORDS = {
    "Full-time": ("full", "vollzeit", "permanent"),
    "Part-time": ("part", "teilzeit"),
    "Contract": ("contract", "freelance", "temporary", "contractor"),
    "Internship": ("intern", "werkstudent", "praktikum", "trainee", "working student"),
}


def _matches_words(text: str, words: tuple[str, ...]) -> bool:
    import re

    low = (text or "").lower()
    return any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", low) for w in words)


def apply_preferences(jobs: list[dict], job_type: str, region: str) -> list[dict]:
    """Keep jobs that fit the chosen type and region.

    Listings that do not state a type or a location are kept: missing data is
    not a reason to hide a job.
    """
    out = []
    for job in jobs:
        etype = str(job.get("employment_type") or "")
        if job_type in _TYPE_WORDS and etype:
            text = f"{etype} {job.get('title') or ''}"
            if not _matches_words(text, _TYPE_WORDS[job_type]):
                continue
        loc = f"{job.get('location_text') or ''} {job.get('country_hint') or ''}".strip()
        if region in _REGION_WORDS and loc and not _matches_words(loc, _REGION_WORDS[region]):
            continue
        out.append(job)
    return out


@st.cache_data(show_spinner=False, max_entries=16)
def rank_meaning_cached(
    resume_text: str, feed_key: str, job_ids: tuple[str, ...], k: int
) -> list[dict]:
    from jobfeed.insights import rank_by_meaning

    feed = load_feed()
    wanted = set(job_ids)
    jobs = [j for j in feed.get("jobs") or [] if str(j.get("id")) in wanted]
    return rank_by_meaning(resume_text, jobs, k=k)


@st.cache_data(show_spinner=False, max_entries=16)
def rank_subset(
    resume_text: str, feed_key: str, job_ids: tuple[str, ...]
) -> tuple[list[dict], dict]:
    """run_funnel on the jobs in the user's technical lanes."""
    from jobfeed.funnel import run_funnel

    feed = load_feed()
    wanted = set(job_ids)
    jobs = [_job_from_dict(j) for j in feed.get("jobs") or [] if str(j.get("id")) in wanted]
    results, stats = run_funnel(resume_text, jobs, k=SHORTLIST_SIZE)
    return list(results or []), dict(stats or {})


@st.cache_data(show_spinner=False, max_entries=16)
def read_profile(resume_text: str) -> dict:
    from backend.matching.skill_extractor import extract_skills
    from jobfeed.categories import suggest_categories
    from jobfeed.funnel import extract_resume_title, extract_resume_years

    return {
        "title": extract_resume_title(resume_text),
        "years": extract_resume_years(resume_text),
        "skills": sorted(set(extract_skills(resume_text))),
        "lanes": suggest_categories(resume_text, limit=3),
    }


@st.cache_data(show_spinner=False)
def ontology_skills() -> list[str]:
    from backend.matching.skill_extractor import get_default_extractor

    return sorted(get_default_extractor().ontology.skills)
