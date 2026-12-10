"""Session history and missing-skill learning links (frontend/ui_history.py, ui_common.py)."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(REPO_ROOT), str(REPO_ROOT / "frontend")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ui_common import learn_url  # noqa: E402
from ui_history import add_history, history_card_html, history_entry  # noqa: E402
from ui_views import _tags  # noqa: E402


def _shortlist(origin: str, lanes: list[str], n_views: int = 4, n_other: int = 0) -> dict:
    views = [
        {"title": f"Job {i}", "company": f"Co {i}", "url": f"https://x.test/{i}", "tier": 1}
        for i in range(n_views)
    ]
    other = [
        {"title": f"Other {i}", "company": "", "url": "", "fit": "Possible match"}
        for i in range(n_other)
    ]
    return {"origin": origin, "lanes": lanes, "views": views, "other": other}


def test_learn_url_is_an_encoded_search():
    url = learn_url("C++")
    assert url.startswith("https://www.google.com/search?q=")
    assert url.endswith("Learn+C%2B%2B+fast")
    assert " " not in learn_url("machine learning")


def test_missing_skill_chips_link_to_learning_search():
    html = _tags(["Docker", "AWS"], "miss", "None")
    assert html.count('class="jp-tag miss jp-learn"') == 2
    assert 'rel="noopener noreferrer"' in html
    assert "Learn+Docker+fast" in html
    # matched skills stay plain chips
    assert "<a " not in _tags(["Python"], "have", "None")


def test_history_entry_keeps_top_three_with_tier_jobs_first():
    entry = history_entry(_shortlist("resume.pdf", ["Software"], 2, 3), datetime(2026, 1, 1, 9, 5))
    assert entry["when"] == "09:05"
    assert [j["title"] for j in entry["top"]] == ["Job 0", "Job 1", "Other 0"]
    assert entry["top"][0]["badge"] == "Tier 1"
    assert entry["shortlist"]["origin"] == "resume.pdf"


def test_add_history_is_newest_first_deduped_and_capped():
    h: list[dict] = []
    for i in range(5):
        h = add_history(h, history_entry(_shortlist(f"r{i}", ["Software"])))
    assert [e["origin"] for e in h] == ["r4", "r3", "r2"]
    h = add_history(h, history_entry(_shortlist("r3", ["Software"])))
    assert [e["origin"] for e in h] == ["r3", "r4", "r2"]
    # same resume, different lanes is a separate run
    h = add_history(h, history_entry(_shortlist("r3", ["Data"])))
    assert [(e["origin"], e["lanes"]) for e in h][:2] == [("r3", ["Data"]), ("r3", ["Software"])]


def test_history_card_escapes_and_links():
    sl = _shortlist("<b>x</b>.pdf", ["Software"], 1)
    html = history_card_html(history_entry(sl))
    assert "<b>x</b>" not in html and "&lt;b&gt;" in html
    assert 'href="https://x.test/0"' in html


def _model_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return False
    hit = try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2", "config.json")
    return isinstance(hit, str) and Path(hit).exists()


@pytest.mark.skipif(
    not (REPO_ROOT / "data" / "live" / "snapshot_latest.json").exists(),
    reason="no snapshot to rank against",
)
@pytest.mark.skipif(not _model_cached(), reason="all-MiniLM-L6-v2 is not in the local cache")
def test_history_reopens_a_past_shortlist_without_reupload(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("PRIORITIZER_FEED", "snapshot")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    at = AppTest.from_file(str(REPO_ROOT / "frontend" / "app.py"), default_timeout=180)
    at.run()
    at.selectbox(key="sample_choice").select("Software developer").run()
    at.button(key="analyze").click().run()
    at.button(key="wz_next1").click().run()
    at.button(key="wz_next2").click().run()
    at.button(key="rank").click().run()
    assert not at.exception, at.exception
    assert len(at.session_state["history"]) == 1

    # Start over: the shortlist is gone but the history card stays.
    at.button(key="wz_restart4").click().run()
    assert not at.exception, at.exception
    md = "\n".join(m.value for m in at.markdown)
    assert "Recent analyses" in md and "Your Shortlist" not in md

    at.button(key="hist_open_0").click().run()
    assert not at.exception, at.exception
    assert "Your Shortlist" in "\n".join(m.value for m in at.markdown)
