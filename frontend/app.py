"""Streamlit UI for the AI-Based Job Application Prioritizer.

Flow: the user gives a resume (upload or paste), we rank today's live job
listings against it with jobfeed.funnel.run_funnel, and show a tiered
shortlist with a "Why this job?" panel per row.

Jobs always come from the live feed (jobfeed.live_fetcher.fetch_live_jobs),
cached for 15 minutes. If that module is missing or fails, the app reads
data/live/snapshot_latest.json itself. Set PRIORITIZER_FEED=snapshot to skip
the network entirely (used by tests and for offline demos).

Every key read from the funnel output uses .get() with a default, so the UI
keeps working while the ranking code changes underneath it.

Scores rank jobs for one resume. They are not hiring probabilities.
"""

from __future__ import annotations

import sys
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = FRONTEND_DIR.parent
for _p in (str(REPO_ROOT), str(FRONTEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import streamlit as st  # noqa: E402

# The UI lives in frontend/ui_*.py, one module per area. Names used by the
# tests and by older imports are re-exported here.
from ui_common import FAVICON_SVG, _load_css, log  # noqa: E402
from ui_dashboard import pipeline_html, tier_bar_html  # noqa: E402,F401
from ui_explore import render_categories, render_search  # noqa: E402
from ui_feed import (  # noqa: E402,F401
    _read_upload,
    apply_preferences,
    feed_stats,
    load_feed,
    stats_strip_html,
)
from ui_history import render_history  # noqa: E402
from ui_landing import (  # noqa: E402
    nav_html,
    render_cta,
    render_faq,
    render_features,
    render_footer,
    render_hero,
    render_how_it_works,
    render_proof,
    render_reasons,
)
from ui_tracker import (  # noqa: E402,F401
    render_tracker,
    tracker_csv,
    tracker_from_csv,
    tracker_metrics,
)
from ui_views import build_csv, build_views, shortlist_html  # noqa: E402,F401
from ui_wizard import _demo_from_url, render_wizard  # noqa: E402


def main() -> None:
    st.set_page_config(
        page_title="Job Prioritizer | Rank remote jobs against your resume",
        page_icon=FAVICON_SVG,
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _load_css()
    # Streamlit drops a widget's value when the widget is not on screen in a
    # run. The wizard hides earlier steps, so re-assign their values each run.
    for key in ("w_title", "w_add_skills", "w_lanes", "w_type", "w_region"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]

    try:
        with st.spinner("Loading today's listings..."):
            feed = load_feed()
    except Exception:
        log.exception("feed load failed")
        feed = {
            "jobs": [],
            "source": "empty",
            "fetched_at": "",
            "per_source": {},
            "warning": "The job feed could not be loaded. Try again in a few minutes.",
        }

    _demo_from_url(feed)
    st.markdown(nav_html(), unsafe_allow_html=True)
    render_hero(feed)
    render_wizard(feed)
    render_history()
    render_proof()
    render_how_it_works()
    render_features()
    render_reasons()
    render_search(feed)
    render_categories(feed)
    render_tracker()
    render_faq()
    render_cta()
    render_footer()


if __name__ == "__main__":
    main()
