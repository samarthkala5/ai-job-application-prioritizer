"""scripts/prioritize.py: the command-line entry point agents use."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = REPO_ROOT / "data" / "live" / "snapshot_latest.json"
RESUME = """Jane Doe
Machine Learning Engineer
Summary: 2 years building ML models in Python with PyTorch, scikit-learn and SQL.
Skills: Python, PyTorch, TensorFlow, scikit-learn, SQL, Docker, Git, Pandas, NumPy
"""


def _cli():
    spec = importlib.util.spec_from_file_location(
        "prioritize_cli", REPO_ROOT / "scripts" / "prioritize.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _model_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return False
    hit = try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2", "config.json")
    return isinstance(hit, str) and os.path.exists(hit)


def test_read_resume_rejects_bad_input(tmp_path):
    cli = _cli()
    short = tmp_path / "short.txt"
    short.write_text("hi")
    with pytest.raises(ValueError):
        cli.read_resume(short)
    with pytest.raises(ValueError):
        cli.read_resume(tmp_path / "resume.png")
    ok = tmp_path / "resume.txt"
    ok.write_text(RESUME)
    assert "PyTorch" in cli.read_resume(ok)


def test_to_record_shapes_a_funnel_row():
    rec = _cli().to_record(
        1,
        {
            "tier": 2,
            "title": "ML Engineer",
            "hybrid_score": 0.61234,
            "skill_overlap": 0.6,
            "matched_skills": ["Python"],
            "missing_skills": ["CI/CD"],
        },
    )
    assert rec["score"] == 0.612 and rec["parts"]["skill_overlap"] == 0.6
    assert rec["missing_skills"][0]["learn"].endswith("Learn+CI%2FCD+fast")
    assert rec["parts"]["semantic"] is None


def test_missing_file_exits_2(capsys):
    assert _cli().main(["--resume", "/definitely/not/here.pdf"]) == 2
    assert "error" in capsys.readouterr().err


@pytest.mark.skipif(not SNAPSHOT.exists(), reason="no snapshot")
@pytest.mark.skipif(not _model_cached(), reason="all-MiniLM-L6-v2 is not in the local cache")
def test_offline_json_is_clean_and_deterministic(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    resume = tmp_path / "resume.txt"
    resume.write_text(RESUME)
    cli = _cli()
    outs = []
    for _ in range(2):
        assert cli.main(["--resume", str(resume), "--offline", "--json", "--top", "5"]) == 0
        outs.append(capsys.readouterr().out)
    report = json.loads(outs[0])  # stdout must be pure JSON
    assert outs[0] == outs[1]
    assert report["feed"]["source"] == "snapshot"
    assert 0 < len(report["jobs"]) <= 5
    assert [j["tier"] for j in report["jobs"]] == sorted(j["tier"] for j in report["jobs"])
