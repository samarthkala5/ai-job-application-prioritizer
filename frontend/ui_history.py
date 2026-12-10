"""Session history: past analyses kept in this browser session.

Every ranking run saves its top three jobs plus the full shortlist, so the
user can reopen an earlier result without uploading the resume again. Like
the tracker, nothing leaves the session: no account, no disk, no server log.
"""

from __future__ import annotations

from datetime import datetime

import streamlit as st
from ui_common import _anchor, _esc, _safe_url, _section_head

HISTORY_KEY = "history"
HISTORY_LIMIT = 3
TOP_N = 3


def _top_jobs(shortlist: dict, n: int = TOP_N) -> list[dict]:
    """Best n jobs of a shortlist: tiered technical jobs first, then other lanes."""
    picks: list[dict] = []
    for v in shortlist.get("views") or []:
        picks.append(
            {
                "title": str(v.get("title") or "Untitled role"),
                "company": str(v.get("company") or ""),
                "url": _safe_url(v.get("url")),
                "badge": f"Tier {v.get('tier')}",
            }
        )
    for o in shortlist.get("other") or []:
        picks.append(
            {
                "title": str(o.get("title") or "Untitled role"),
                "company": str(o.get("company") or ""),
                "url": _safe_url(o.get("url")),
                "badge": str(o.get("fit") or "Other lane"),
            }
        )
    return picks[:n]


def history_entry(shortlist: dict, when: datetime | None = None) -> dict:
    """One history record for a finished ranking run."""
    when = when or datetime.now()
    return {
        "when": when.strftime("%H:%M"),
        "origin": str(shortlist.get("origin") or "your resume"),
        "lanes": list(shortlist.get("lanes") or []),
        "top": _top_jobs(shortlist),
        "shortlist": shortlist,
    }


def add_history(history: list[dict], entry: dict, limit: int = HISTORY_LIMIT) -> list[dict]:
    """Newest first. A rerun of the same resume and lanes replaces the old record."""
    same = (entry["origin"], entry["lanes"])
    kept = [h for h in history if (h.get("origin"), h.get("lanes")) != same]
    return [entry, *kept][:limit]


def remember_run(shortlist: dict) -> None:
    """Called by the wizard after every successful ranking."""
    history = list(st.session_state.get(HISTORY_KEY) or [])
    st.session_state[HISTORY_KEY] = add_history(history, history_entry(shortlist))


def _reopen(index: int) -> None:
    history = st.session_state.get(HISTORY_KEY) or []
    if 0 <= index < len(history):
        st.session_state["shortlist"] = history[index]["shortlist"]
        st.session_state["origin"] = history[index]["origin"]
        st.session_state["step"] = 4
        st.session_state["scroll_wizard"] = True


def history_card_html(entry: dict) -> str:
    lanes = ", ".join(entry.get("lanes") or []) or "your lanes"
    rows = []
    for job in entry.get("top") or []:
        title = _esc(job["title"])
        if job.get("url"):
            title = (
                f'<a href="{_esc(job["url"])}" target="_blank" '
                f'rel="noopener noreferrer">{title}</a>'
            )
        rows.append(
            f'<li><span class="jp-hist-badge">{_esc(job["badge"])}</span>{title}'
            f'<span class="jp-hist-co">{_esc(job["company"])}</span></li>'
        )
    jobs = "".join(rows) or "<li>No jobs made the shortlist.</li>"
    return (
        f'<p class="jp-hist-meta"><b>{_esc(entry["when"])}</b> · {_esc(entry["origin"])}'
        f' · {_esc(lanes)}</p><ol class="jp-hist-top">{jobs}</ol>'
    )


def render_history() -> None:
    history = st.session_state.get(HISTORY_KEY) or []
    if not history:
        return
    _anchor("history")
    _section_head(
        "Your history",
        "Recent analyses",
        "Your last runs in this session, top three jobs each. Reopen one without uploading again.",
    )
    cols = st.columns(min(len(history), HISTORY_LIMIT), gap="medium")
    for i, entry in enumerate(history[:HISTORY_LIMIT]):
        with cols[i], st.container(border=True, key=f"hist_card_{i}"):
            st.markdown(history_card_html(entry), unsafe_allow_html=True)
            st.button(
                "Open this shortlist",
                key=f"hist_open_{i}",
                on_click=_reopen,
                args=(i,),
                width="stretch",
            )
