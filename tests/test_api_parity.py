"""Same resume and snapshot through Python directly and through the API.

Two Python paths exist and the API has one route for each:
  scripts/prioritize.py            -> POST /api/rank/cli
  the Streamlit wizard (frontend/) -> POST /api/rank
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("streamlit")
from fastapi.testclient import TestClient  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from api import core, main  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent


def _model_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return False
    hit = try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2", "config.json")
    return isinstance(hit, str) and os.path.exists(hit)


pytestmark = pytest.mark.skipif(not _model_cached(), reason="all-MiniLM-L6-v2 is not cached")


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


def _plain(value):
    """What a value looks like after a trip through JSON."""
    return json.loads(json.dumps(value))


@pytest.mark.parametrize("sample", list(core.SAMPLE_RESUMES))
def test_cli_report_is_identical(client, tmp_path, capsys, sample):
    resume = tmp_path / "resume.txt"
    resume.write_text(core.SAMPLE_RESUMES[sample], encoding="utf-8")
    assert core.cli.main(["--resume", str(resume), "--offline", "--json"]) == 0
    expected = json.loads(capsys.readouterr().out)
    got = client.post("/api/rank/cli", json={"resume_text": core.SAMPLE_RESUMES[sample]}).json()
    assert got == expected
    assert got["jobs"]


def _wizard(sample: str, choices: dict) -> dict:
    """Run the real Streamlit wizard and return the shortlist it shows."""
    at = AppTest.from_file(str(REPO_ROOT / "frontend" / "app.py"), default_timeout=300)
    at.run()
    at.selectbox(key="sample_choice").select(sample).run()
    at.button(key="analyze").click().run()
    if "title" in choices:
        at.text_input(key="w_title").set_value(choices["title"])
    if "add_skills" in choices:
        at.multiselect(key="w_add_skills").set_value(choices["add_skills"])
    at.button(key="wz_next1").click().run()
    for key, state in (("lanes", "w_lanes"), ("job_type", "w_type"), ("region", "w_region")):
        if key in choices:
            at.session_state[state] = choices[key]
    at.button(key="wz_next2").click().run()
    at.button(key="rank").click().run()
    assert not at.exception, at.exception
    return at.session_state["shortlist"]


CASES = {
    **{name: (name, {}) for name in core.SAMPLE_RESUMES},
    "edited profile, mixed lanes, region and type": (
        "Software developer",
        {
            "title": "Junior Backend Developer",
            "add_skills": ["Kubernetes"],
            "lanes": ["software", "devops", "data-science", "marketing", "sales"],
            "job_type": "Full-time",
            "region": "Europe",
        },
    ),
    "non-technical lanes only": ("Data analyst", {"lanes": ["marketing", "sales", "finance"]}),
}


@pytest.mark.parametrize("case", list(CASES))
def test_ranking_matches_the_streamlit_wizard(client, case):
    sample, choices = CASES[case]
    expected = _wizard(sample, choices)
    body = {"resume_text": core.SAMPLE_RESUMES[sample], **choices}
    got = client.post("/api/rank", json=body).json()

    views = [{k: v for k, v in view.items() if k != "source_name"} for view in got["views"]]
    assert views == _plain(expected["views"])
    for key in ("other", "stats", "payoff", "saved", "lanes", "hidden_zero", "pool", "tech_pool"):
        assert got[key] == _plain(expected[key]), key
    if case.startswith("edited"):
        assert got["views"] and got["other"]
    elif case.startswith("non-technical"):
        assert got["other"] and not got["views"]
    else:
        assert got["views"]

    csv = client.post("/api/shortlist.csv", json={"views": got["views"]})
    assert csv.content == core.build_csv(expected["views"])


def test_offline_ranking_makes_no_network_calls(tmp_path):
    """With the snapshot flag and HF_HUB_OFFLINE, ranking opens no connection."""
    script = tmp_path / "check.py"
    script.write_text(
        """
import socket, sys
sys.path.insert(0, sys.argv[1])
attempts = []
real_connect = socket.socket.connect
def connect(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6):
        attempts.append(address)
        raise OSError("blocked")
    return real_connect(self, address)
def lookup(host, *args, **kwargs):
    attempts.append(host)
    raise OSError("blocked")
socket.socket.connect = connect
socket.getaddrinfo = lookup
from api import core
result = core.rank_shortlist(
    core.SAMPLE_RESUMES["ML engineer"], None, "Any type", "Anywhere", None, []
)
assert result["views"]
print("attempts", len(attempts))
""",
        encoding="utf-8",
    )
    env = {**os.environ, "PRIORITIZER_FEED": "snapshot", "HF_HUB_OFFLINE": "1"}
    done = subprocess.run(
        [sys.executable, str(script), str(REPO_ROOT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=True,
    )
    assert "attempts 0" in done.stdout
