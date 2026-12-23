"""packages/shared-types describes the API. These tests stop the two drifting."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from api import core, main  # noqa: E402

TYPES = Path(__file__).resolve().parent.parent / "packages" / "shared-types" / "index.d.ts"


def _interfaces() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    pattern = r"export interface (\w+)(?: extends (\w+))? \{\n(.*?)\n\}"
    for name, parent, body in re.findall(pattern, TYPES.read_text(encoding="utf-8"), re.S):
        fields = {m.strip('"') for m in re.findall(r'^  ("[^"]+"|\w+)\??:', body, re.M)}
        found[name] = fields | found.get(parent, set())
    return found


FIELDS = _interfaces()


def _model_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return False
    hit = try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2", "config.json")
    return isinstance(hit, str) and os.path.exists(hit)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("PRIORITIZER_FEED", "snapshot")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    core.clear_feed_cache()
    yield
    core.clear_feed_cache()


@pytest.fixture
def client():
    return TestClient(main.app)


def test_every_interface_was_parsed():
    assert {"Job", "OtherJob", "Shortlist", "Meta", "Snapshot", "Application"} <= set(FIELDS)
    assert "skill_overlap" in FIELDS["Job"]  # inherited from ScoreBreakdown


def test_meta_profile_and_tracker_shapes(client):
    meta = client.get("/api/meta").json()
    assert set(meta) == FIELDS["Meta"]
    assert set(meta["feed"]) == FIELDS["Snapshot"]
    assert set(meta["lanes"][0]) == FIELDS["Lane"]
    profile = client.post("/api/profile", json={"resume_text": meta["samples"]["ML engineer"]})
    assert set(profile.json()) == FIELDS["Profile"]
    metrics = client.post("/api/tracker/metrics", json={"rows": []}).json()
    assert set(metrics) == FIELDS["TrackerMetrics"]
    assert FIELDS["Application"] == set(core.tracker_from_csv(b"Job\nA\n")[0])


@pytest.mark.skipif(not _model_cached(), reason="all-MiniLM-L6-v2 is not cached")
def test_shortlist_shape(client):
    text = core.SAMPLE_RESUMES["Software developer"]
    body = {"resume_text": text, "lanes": ["software", "data-science", "marketing", "sales"]}
    got = client.post("/api/rank", json=body).json()
    assert set(got) == FIELDS["Shortlist"]
    assert got["views"] and got["other"] and got["payoff"]
    assert set(got["views"][0]) == FIELDS["Job"]
    assert set(got["other"][0]) == FIELDS["OtherJob"]
    assert set(got["payoff"][0]) == FIELDS["SkillPayoff"]
    assert set(got["views"][0]["effort_chance"][0]) == FIELDS["EffortChance"]


def test_python_health_is_part_of_the_health_type(client):
    assert set(client.get("/api/health").json()) <= FIELDS["Health"]


def test_rank_request_type_matches_the_model():
    assert FIELDS["RankRequest"] == set(main.RankRequest.model_fields)
