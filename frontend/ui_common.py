"""Shared constants, HTML helpers and small session-state actions for the UI."""

from __future__ import annotations

import html
import logging
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import streamlit as st

FRONTEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = FRONTEND_DIR.parent

log = logging.getLogger("prioritizer.ui")


SNAPSHOT_PATH = REPO_ROOT / "data" / "live" / "snapshot_latest.json"


SHORTLIST_SIZE = 12


MIN_RESUME_CHARS = 40


WEIGHTS = {"skill_overlap": 0.40, "semantic": 0.30, "experience": 0.20, "title": 0.10}


TIER_FALLBACK_LABELS = {
    1: "Top priority",
    2: "Good fit, learn a skill",
    3: "Needs a few skills",
}


SOURCE_NAMES = {"arbeitnow": "Arbeitnow", "remotive": "Remotive"}


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value: object) -> object:
    """Titles come from outside job boards. A leading = + - @ would run as a formula."""
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def csv_unsafe(value: str) -> str:
    """Undo csv_safe when a file we wrote is imported again."""
    if value.startswith("'") and value[1:].startswith(_FORMULA_START):
        return value[1:]
    return value


def _esc(value: Any) -> str:
    """HTML-escape a value and neutralise '$' so Streamlit never reads it as math."""
    return html.escape(str(value), quote=True).replace("$", "&#36;")


def _num(value: Any, default: float | None = 0.0) -> float | None:
    """Return value as a float, or default when it is missing or not numeric."""
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _fmt(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _source_name(key: str) -> str:
    return SOURCE_NAMES.get(str(key).lower(), str(key).capitalize() or "the job board")


LEARN_SEARCH = "https://www.google.com/search?q="


def learn_url(skill: str) -> str:
    """A web search for a fast way to learn one skill, e.g. 'Learn Docker fast'."""
    return LEARN_SEARCH + quote_plus(f"Learn {skill.strip()} fast")


def _safe_url(url: Any) -> str:
    url = str(url or "").strip()
    return url if url.startswith(("http://", "https://")) else ""


def _load_css() -> None:
    try:
        css = (FRONTEND_DIR / "style.css").read_text(encoding="utf-8")
    except OSError:
        return
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


GITHUB_URL = "https://github.com/samarthkala5/ai-job-application-prioritizer"


# Empty hides the panel. The old listing page returns 404, and the panel describes
# the Pro package, so set this once the Pro listing is live.
AGENSI_SKILL_URL = ""


def agent_skill_url() -> str:
    """Agensi listing of the agent skill, linked from the dashboard panel.

    AGENSI_SKILL_URL in the environment or in Streamlit secrets overrides the
    default; an empty string hides the panel. Anything that is
    not https is treated as empty.
    """
    url = os.environ.get("AGENSI_SKILL_URL")
    if url is None:
        try:
            url = st.secrets.get("AGENSI_SKILL_URL")
        except Exception:  # no secrets file at all
            url = None
    url = AGENSI_SKILL_URL if url is None else str(url)
    url = url.strip()
    return url if url.startswith("https://") else ""


FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="10" fill="#145A41"/>'
    '<text x="32" y="47" text-anchor="middle" font-family="Georgia, serif" '
    'font-size="44" font-weight="700" fill="#FFFFFF">J</text></svg>'
)


TIER_SHORT = {1: "Top priority", 2: "Learn a skill", 3: "Needs a few skills"}


STEP_NAMES = ("Check your profile", "Choose your lanes", "Review screening", "Your dashboard")


JOB_TYPES = ("Any type", "Full-time", "Part-time", "Contract", "Internship")


REGIONS = ("Anywhere", "Worldwide-friendly", "Europe", "UK", "USA and Americas", "India and Asia")


TRACK_STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]


TRACK_COLUMNS = ["Job", "Company", "Lane", "Status", "Applied on", "Follow up", "Notes", "Link"]


_ICONS = {
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "filter": '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 '
    '17"/><polyline points="2 12 12 17 22 12"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" '
    'cy="12" r="2"/>',
    "trend": '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/>'
    '<polyline points="17 6 23 6 23 12"/>',
    "clipboard": '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 '
    '2-2h2"/><rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 '
    '10 0v4"/>',
    "search": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline '
    'points="14 2 14 8 20 8"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 '
    '11.01"/>',
}


def _icon(name: str) -> str:
    return (
        '<svg class="jp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICONS[name]}</svg>'
    )


def _anchor(name: str) -> None:
    st.markdown(f'<div id="{name}" class="jp-anchor"></div>', unsafe_allow_html=True)


def _section_head(kicker: str, title: str, lede: str = "") -> None:
    lede_html = f'<p class="jp-sec-lede">{lede}</p>' if lede else ""
    st.markdown(
        f'<div class="jp-sec-head"><p class="jp-overline">{kicker}</p>'
        f'<h2 class="jp-h2">{title}</h2>{lede_html}</div>',
        unsafe_allow_html=True,
    )


def _go(step: int) -> None:
    st.session_state["step"] = step
    st.session_state["scroll_wizard"] = True


def _restart() -> None:
    for k in ("step", "shortlist", "profile", "resume_final", "resume_raw"):
        st.session_state.pop(k, None)
