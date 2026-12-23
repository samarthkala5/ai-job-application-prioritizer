"""Regression tests: CSV exports must not carry live spreadsheet formulas."""

import csv
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "frontend"))

import ui_feed  # noqa: E402
from ui_common import TRACK_COLUMNS, csv_safe  # noqa: E402
from ui_tracker import tracker_csv, tracker_from_csv  # noqa: E402
from ui_views import build_csv  # noqa: E402

EVIL = '=HYPERLINK("http://example.com","x")'


def _view(title):
    return {
        "title": title,
        "company": "@acme",
        "tier": 1,
        "tier_label": "Apply now",
        "skill_overlap": 0.5,
        "missing_count": 0,
        "matched": ["python"],
        "missing": [],
        "score": 0.5,
        "semantic": 0.5,
        "experience": 1.0,
        "title_match": 0.5,
        "url": "https://example.com/job",
        "source": "remotive",
    }


def test_shortlist_csv_neutralises_formulas():
    row = next(csv.DictReader(io.StringIO(build_csv([_view(EVIL)]).decode("utf-8"))))
    assert row["job_title"] == "'" + EVIL
    assert row["company"] == "'@acme"
    assert row["skill_match_pct"] == "50"


def test_tracker_csv_neutralises_and_round_trips():
    original = {c: "" for c in TRACK_COLUMNS} | {"Job": EVIL, "Status": "Saved"}
    data = tracker_csv([original])
    assert "'=HYPERLINK" in data.decode("utf-8")
    assert tracker_from_csv(data)[0]["Job"] == EVIL


def test_plain_text_is_untouched():
    assert csv_safe("Senior Engineer - Remote") == "Senior Engineer - Remote"
    assert csv_safe(42) == 42


def test_live_feed_refresh_respects_remotive_limit():
    assert 24 * 3600 / ui_feed.FEED_TTL_SECONDS <= 4
