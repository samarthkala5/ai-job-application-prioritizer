"""api/: the HTTP adapter. Parity with the CLI and Streamlit is in test_api_parity.py."""

from __future__ import annotations

import io
import logging

import pytest

pytest.importorskip("fastapi")
import docx  # noqa: E402
import pymupdf  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api import core, main  # noqa: E402

SECRET = "Zebediah Quillfeather, private resume text"


@pytest.fixture(autouse=True)
def offline_feed(monkeypatch):
    monkeypatch.setenv("PRIORITIZER_FEED", "snapshot")
    core.clear_feed_cache()
    yield
    core.clear_feed_cache()


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)


def test_health_does_not_load_the_feed(client, monkeypatch):
    monkeypatch.setattr(core, "get_feed", lambda: pytest.fail("health loaded the feed"))
    assert client.get("/api/health").json() == {"status": "ok", "offline": True}


def test_meta_reports_the_offline_snapshot(client):
    data = client.get("/api/meta").json()
    assert data["offline"] is True
    assert data["feed"]["source"] == "snapshot" and data["feed"]["count"] == 100
    assert sum(lane["count"] for lane in data["lanes"]) <= 100
    assert len(data["skills"]) > 50 and len(data["samples"]) == 5


@pytest.mark.parametrize(
    "body",
    [{"resume_text": 5}, {"resume_text": SECRET, "surprise": 1}, {}],
)
def test_invalid_bodies_are_rejected_without_echoing_them(client, body):
    res = client.post("/api/rank", json=body)
    assert res.status_code == 422
    assert res.json()["error"].startswith("Invalid request")
    assert "Zebediah" not in res.text


@pytest.mark.parametrize("text", ["", "   ", "too short", "x" * (core.MAX_RESUME_CHARS + 1)])
def test_unrankable_resumes_get_a_plain_message(client, text):
    res = client.post("/api/rank/cli", json={"resume_text": text})
    assert res.status_code == 422
    assert "Traceback" not in res.text


def test_crash_returns_a_generic_error_and_logs_no_text(client, monkeypatch, caplog):
    def boom(*_a, **_k):
        raise RuntimeError(f"failed on {SECRET}")

    monkeypatch.setattr(core, "rank_shortlist", boom)
    with caplog.at_level(logging.ERROR):
        res = client.post("/api/rank", json={"resume_text": SECRET})
    assert res.status_code == 500
    assert "Zebediah" not in res.text and "RuntimeError" not in res.text
    assert "Zebediah" not in caplog.text


def test_parse_pdf_and_docx(client):
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Python developer with Docker")
    res = client.post("/api/resume/parse?type=pdf", content=pdf.tobytes())
    assert "Python developer" in res.json()["text"]

    document, buffer = docx.Document(), io.BytesIO()
    document.add_paragraph("Data analyst with SQL")
    document.save(buffer)
    res = client.post("/api/resume/parse?type=docx", content=buffer.getvalue())
    assert "Data analyst" in res.json()["text"]


def test_parse_rejects_damaged_unsupported_and_oversized_files(client):
    bad = client.post("/api/resume/parse?type=pdf", content=b"not a pdf")
    assert bad.status_code == 422 and "couldn't read" in bad.json()["error"]
    assert client.post("/api/resume/parse?type=exe", content=b"x").status_code == 422
    big = client.post("/api/resume/parse?type=pdf", content=b"0" * (main.MAX_UPLOAD_BYTES + 1))
    assert big.status_code == 413


def test_tracker_csv_round_trip_and_metrics(client):
    rows = [
        {"Job": "A", "Status": "Applied", "Applied on": "2026-12-01", "Follow up": None},
        {"Job": "B", "Status": "Interview"},
    ]
    exported = client.post("/api/tracker.csv", json={"rows": rows})
    assert exported.headers["content-type"].startswith("text/csv")
    back = client.post("/api/tracker/import", content=exported.content).json()["rows"]
    assert [r["Job"] for r in back] == ["A", "B"]
    assert back[0]["Applied on"] == "2026-12-01" and back[0]["Follow up"] is None
    metrics = client.post("/api/tracker/metrics", json={"rows": rows}).json()
    assert metrics["sent"] == 2 and metrics["reply_rate"] == 0.5


def test_shortlist_csv_needs_the_fields_it_writes(client):
    assert client.post("/api/shortlist.csv", json={"views": [{"title": "x"}]}).status_code == 422


def test_live_feed_is_cached_and_fallbacks_expire_sooner(monkeypatch):
    calls = []

    def fake_load():
        calls.append(1)
        return {"jobs": [], "source": "live"}

    monkeypatch.setattr(core.ui_feed.load_feed, "__wrapped__", fake_load)
    core.get_feed()
    core.get_feed()
    assert len(calls) == 1
    assert core._ttl({"source": "live"}) == core.DEFAULT_FEED_TTL
    assert core._ttl({"source": "snapshot"}) == core.FALLBACK_TTL
    monkeypatch.setenv("PRIORITIZER_FEED_TTL", "0")
    core.clear_feed_cache()
    core.get_feed()
    core.get_feed()
    assert len(calls) == 3
