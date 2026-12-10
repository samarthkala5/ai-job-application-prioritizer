"""The paid skill's memory and tailoring scripts: track_jobs.py and tailor_brief.py."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import pytest

SCRIPTS = (
    Path(__file__).resolve().parent.parent
    / "agensi"
    / "job-application-prioritizer-pro"
    / "scripts"
)


def _load(name: str):  # noqa: ANN202
    spec = importlib.util.spec_from_file_location(f"agensi_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


track = _load("track_jobs")
tailor = _load("tailor_brief")


def _job(rank: int, tier: int, title: str, url: str | None = None, **extra: object) -> dict:
    return {
        "rank": rank,
        "tier": tier,
        "title": title,
        "company": f"Co{rank}",
        "url": url if url is not None else f"https://jobs.example/{title.lower()}",
        **extra,
    }


def _report(*jobs: dict) -> dict:
    return {"jobs": list(jobs)}


# --- track_jobs: diff ---------------------------------------------------------
def test_first_run_remembers_everything() -> None:
    state = track.load_state(Path("/nonexistent/tracker.json"))
    result = track.diff(state, _report(_job(1, 1, "A"), _job(2, 2, "B")), date(2026, 12, 11))
    assert result["first_run"] and len(result["new"]) == 2
    assert len(state["seen"]) == 2 and state["runs"][0]["date"] == "2026-12-11"


def test_second_run_reports_new_moved_and_dropped() -> None:
    state = track.load_state(Path("/nonexistent"))
    track.diff(state, _report(_job(1, 2, "A"), _job(2, 1, "B"), _job(3, 2, "C")), date(2026, 12, 4))
    result = track.diff(
        state,
        _report(_job(1, 1, "A"), _job(2, 2, "B"), _job(3, 2, "D")),
        date(2026, 12, 11),
    )
    assert result["last_run"] == "2026-12-04"
    assert [j["title"] for j in result["new"]] == ["D"]
    assert [(j["title"], j["was_tier"]) for j in result["moved_up"]] == [("A", 2)]
    assert [(j["title"], j["was_tier"]) for j in result["moved_down"]] == [("B", 1)]
    assert [j["title"] for j in result["dropped_off"]] == ["C"]
    assert state["seen"][track.job_key(_job(1, 1, "A"))]["first_seen"] == "2026-12-04"


def test_job_key_ignores_fragment_and_trailing_slash_and_falls_back() -> None:
    assert track.job_key({"url": "https://x.io/j/1/#apply"}) == "https://x.io/j/1"
    assert track.job_key({"url": "", "company": "Acme ", "title": "Dev  Ops"}) == "acme |dev ops"


def test_run_history_is_capped() -> None:
    state = track.load_state(Path("/nonexistent"))
    for day in range(1, 40):
        track.diff(state, _report(_job(1, 1, "A")), date(2026, 1, 1).replace(day=min(day, 28)))
    assert len(state["runs"]) == 30


# --- track_jobs: applications --------------------------------------------------
def test_applied_sets_a_follow_up_a_week_out_and_shows_when_due() -> None:
    state = track.load_state(Path("/nonexistent"))
    entry = track.set_status(state, _job(1, 1, "A"), "applied", date(2026, 12, 11), "via referral")
    assert entry["applied_on"] == "2026-12-11" and entry["follow_up"] == "2026-12-18"
    assert track.list_applications(state, date(2026, 12, 17), due_only=True) == []
    due = track.list_applications(state, date(2026, 12, 18), due_only=True)
    assert [r["title"] for r in due] == ["A"] and due[0]["note"] == "via referral"


def test_closing_an_application_clears_its_follow_up() -> None:
    state = track.load_state(Path("/nonexistent"))
    track.set_status(state, _job(1, 1, "A"), "applied", date(2026, 12, 1))
    entry = track.set_status(state, _job(1, 1, "A"), "rejected", date(2026, 12, 9))
    assert entry["follow_up"] is None and entry["applied_on"] == "2026-12-01"
    assert track.list_applications(state, date(2026, 12, 30), due_only=True) == []


def test_resolve_job_by_rank_needs_a_report() -> None:
    state = track.load_state(Path("/nonexistent"))
    report = _report(_job(1, 1, "A"), _job(2, 2, "B"))
    assert track.resolve_job("2", report, state)["title"] == "B"
    with pytest.raises(ValueError):
        track.resolve_job("2", None, state)
    with pytest.raises(ValueError):
        track.resolve_job("9", report, state)


def test_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report = tmp_path / "ranked.json"
    report.write_text(json.dumps(_report(_job(1, 1, "A"), _job(2, 2, "B"))), encoding="utf-8")
    state = tmp_path / "tracker.json"
    base = ["--state", str(state), "--today", "2026-12-11"]
    assert track.main([*base, "diff", "--report", str(report)]) == 0
    assert "First run: 2 jobs" in capsys.readouterr().out
    assert (
        track.main([*base, "set", "--report", str(report), "--job", "1", "--status", "applied"])
        == 0
    )
    assert track.main([*base, "--json", "list"]) == 0
    capsys.readouterr()
    out_csv = tmp_path / "apps.csv"
    assert track.main([*base, "export", "--csv", str(out_csv)]) == 0
    rows = list(csv.DictReader(out_csv.open(encoding="utf-8")))
    assert rows[0]["title"] == "A" and rows[0]["status"] == "applied"
    assert track.main([*base, "set", "--job", "5", "--status", "applied"]) == 2


def test_unreadable_report_is_exit_2(tmp_path: Path) -> None:
    bad = tmp_path / "ranked.json"
    bad.write_text("{}", encoding="utf-8")
    assert track.main(["--state", str(tmp_path / "t.json"), "diff", "--report", str(bad)]) == 2


# --- tailor_brief ---------------------------------------------------------------
RESUME = """Jane Roe
Backend Developer
Languages: Python, SQL, JavaScript
- Built REST APIs in Python and Django serving 40k daily users.
- Cut report runtime 60% by rewriting SQL queries with window functions.
"""

DESC = (
    "We need a backend engineer. You will write Python services. "
    "Strong SQL is required. Kubernetes experience is a plus. We offer snacks."
)


def _brief(ranks: list[int] | None = None) -> dict:
    screened = {
        "resume_text": RESUME,
        "resume_title": "Backend Developer",
        "jobs": [{"url": "https://jobs.example/a", "description_text": DESC}],
    }
    report = _report(
        _job(
            1,
            1,
            "A",
            "https://jobs.example/a/",
            matched_skills=["Python", "SQL", "JavaScript"],
            missing_skills=[{"skill": "Kubernetes", "learn": "x"}],
        ),
        _job(2, 2, "B", matched_skills=[], missing_skills=[]),
    )
    return tailor.build_brief(screened, report, ranks)


def test_brief_uses_sentences_as_proof_and_keeps_list_lines_out() -> None:
    job = _brief()["jobs"][0]
    assert job["resume_evidence"]["Python"] == [
        "Built REST APIs in Python and Django serving 40k daily users."
    ]
    assert job["resume_evidence"]["SQL"][0].startswith("Cut report runtime")
    assert job["listed_only"] == ["JavaScript"]
    assert job["do_not_claim"] == ["Kubernetes"]


def test_brief_mirrors_only_the_job_sentences_that_name_its_skills() -> None:
    asks = _brief()["jobs"][0]["job_asks"]
    assert asks == [
        "You will write Python services.",
        "Strong SQL is required.",
        "Kubernetes experience is a plus.",
    ]


def test_brief_defaults_to_tier_1_and_accepts_ranks() -> None:
    assert [j["rank"] for j in _brief()["jobs"]] == [1]
    assert [j["rank"] for j in _brief([2])["jobs"]] == [2]


def test_alias_matching_is_word_bounded_and_case_aware() -> None:
    assert tailor.skill_regex("JavaScript").search("Wrote js tooling")
    assert not tailor.skill_regex("Java").search("JavaScript only")
    assert tailor.skill_regex("Go").search("Services in Go and Rust")
    assert not tailor.skill_regex("Go").search("good to go")
    assert tailor.skill_regex("C++").search("Embedded C++ firmware")


def test_tailor_alias_table_matches_the_ranker() -> None:
    rank = _load("rank_jobs")
    assert list(tailor.ALIASES) == list(rank.ALIASES)
    for name, (aliases, strict) in rank.ALIASES.items():
        loose, cs = tailor.ALIASES[name]
        assert cs == strict
        assert set(loose) == set(aliases) | ({name} if name not in strict else set())


def test_tailor_cli_exit_codes(tmp_path: Path) -> None:
    screened = tmp_path / "screened.json"
    screened.write_text(json.dumps({"resume_text": RESUME, "jobs": []}), encoding="utf-8")
    report = tmp_path / "ranked.json"
    report.write_text(json.dumps(_report(_job(1, 2, "A"))), encoding="utf-8")
    args = ["--screened", str(screened), "--report", str(report)]
    assert tailor.main(args) == 3
    assert tailor.main([*args, "--job", "1"]) == 0
    assert tailor.main(["--screened", str(tmp_path / "missing.json")]) == 2
