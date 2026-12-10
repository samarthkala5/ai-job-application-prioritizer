"""The standalone Agensi package: size limits, scan-safe imports, and parity
with the app's ranking funnel."""

from __future__ import annotations

import ast
import contextlib
import dataclasses
import importlib.util
import io
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PKG = REPO_ROOT / "agensi" / "job-application-prioritizer-pro"
LITE = REPO_ROOT / "agensi" / "job-application-prioritizer"
SCRIPTS = PKG / "scripts"
NETWORK_MODULES = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "ftplib"}
LOCAL_SCRIPTS = ("screen_jobs.py", "rank_jobs.py", "track_jobs.py", "tailor_brief.py")


def _load(name: str):  # noqa: ANN202
    spec = importlib.util.spec_from_file_location(f"agensi_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_every_script_is_under_20kb() -> None:
    scripts = sorted(SCRIPTS.glob("*.py"))
    assert [p.name for p in scripts] == [
        "fetch_jobs.py",
        "rank_jobs.py",
        "screen_jobs.py",
        "tailor_brief.py",
        "track_jobs.py",
    ]
    for path in scripts:
        assert path.stat().st_size < 20_000, path.name


@pytest.mark.parametrize("name", LOCAL_SCRIPTS)
def test_scripts_that_read_local_files_have_no_network_imports(name: str) -> None:
    assert not (_imports(SCRIPTS / name) & NETWORK_MODULES)


def test_fetch_script_never_reads_local_files() -> None:
    source = (SCRIPTS / "fetch_jobs.py").read_text(encoding="utf-8")
    assert "read_text" not in source and "os.environ" not in source
    opens = re.findall(r"(?<!url)open\(([^)]*)\)", source)
    assert opens == ['args.out, "w", encoding="utf-8"']


def test_no_risky_calls_anywhere() -> None:
    for path in SCRIPTS.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        for bad in ("subprocess", "os.system", "shell=True", "eval(", "exec(", "base64"):
            assert bad not in source, (path.name, bad)
        assert _imports(path) <= {
            "__future__", "argparse", "concurrent", "contextlib", "csv", "datetime", "html",
            "json", "numpy", "os", "pathlib", "re", "sentence_transformers", "sklearn",
            "sys", "typing", "urllib", "pymupdf", "docx",
        }, path.name  # fmt: skip


def test_package_text_points_nowhere_else() -> None:
    for path in [PKG / "SKILL.md", *SCRIPTS.glob("*.py")]:
        text = path.read_text(encoding="utf-8").lower()
        assert "github.com" not in text and "streamlit" not in text, path.name


def test_skill_frontmatter() -> None:
    text = (PKG / "SKILL.md").read_text(encoding="utf-8")
    head = text.split("---")[1]
    fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
    assert fields["name"] == "job-application-prioritizer-pro"
    assert re.fullmatch(r"\d+\.\d+\.\d+", fields["version"])
    assert len(fields["description"]) <= 1024 and "http" not in fields["description"]


def test_skill_table_matches_ontology_and_effort_table() -> None:
    from backend.matching.skill_extractor import get_default_extractor
    from jobfeed.skills_meta import SKILL_META

    rank = _load("rank_jobs")
    ontology = get_default_extractor().ontology
    assert list(rank.ALIASES) == list(ontology.skills)
    for name, skill in ontology.skills.items():
        assert rank.ALIASES[name] == (list(skill.aliases), list(skill.case_sensitive_aliases))
        meta = SKILL_META[name]
        assert rank.META[name] == (meta["effort_weeks"], meta["demand"])


def test_skill_extraction_matches_the_app() -> None:
    from backend.matching.skill_extractor import extract_skills

    rank = _load("rank_jobs")
    for text in (
        "C'est un poste. We use C, C++, C# and Go-to-market. Go and golang. Grade C.",
        "React Native, React, reactjs; Node.js and Express; CI/CD on GitHub Actions; ML, RAG.",
        "Spring Boot and Spring; machine-learning; A/B testing; Excel and excel.",
    ):
        assert rank.extract_skills(text) == extract_skills(text)


def test_learn_url_matches_quote_plus() -> None:
    from urllib.parse import quote_plus

    rank = _load("rank_jobs")
    for skill in ("C++", "C#", "CI/CD", "A/B Testing", "Node.js", "Über"):
        assert rank.learn_url(skill).endswith(quote_plus(f"Learn {skill} fast"))


def test_dedupe_matches_the_app() -> None:
    from jobfeed.dedupe import deduplicate_jobs
    from jobfeed.live_fetcher import load_snapshot

    screen = _load("screen_jobs")
    jobs = load_snapshot()
    mine = screen.dedupe([dataclasses.asdict(j) for j in jobs])
    assert sorted(j["id"] for j in mine) == sorted(j.id for j in deduplicate_jobs(jobs))


def _model_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache

        hit = try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2", "config.json")
        return isinstance(hit, str)
    except Exception:
        return False


@pytest.mark.skipif(not _model_cached(), reason="SBERT model not in the local cache")
def test_ranking_matches_the_app_exactly() -> None:
    from frontend.samples import SAMPLE_RESUMES
    from jobfeed.live_fetcher import load_snapshot
    from scripts.prioritize import prioritize

    screen, rank = _load("screen_jobs"), _load("rank_jobs")
    jobs = load_snapshot()
    resume = SAMPLE_RESUMES["ML engineer"]
    with contextlib.redirect_stdout(io.StringIO()):
        expected = prioritize(resume, jobs, 12)
    screened = screen.screen(resume, [dataclasses.asdict(j) for j in jobs], do_dedupe=False)
    screened["resume_text"] = resume
    got = rank.build_report(resume, screened, 12)
    for key in ("jobs", "best_skills_to_learn", "note"):
        assert got[key] == expected[key]
    assert got["stats"]["passed_screening"] == expected["stats"]["passed_screening"]
    assert got["stats"]["tier_counts"] == expected["stats"]["tier_counts"]


def _frontmatter(path: Path) -> dict[str, str]:
    head = path.read_text(encoding="utf-8").split("---")[1]
    return dict(line.split(": ", 1) for line in head.strip().splitlines())


def test_lite_package_is_the_ranking_subset_of_pro() -> None:
    lite_scripts = sorted(p.name for p in (LITE / "scripts").glob("*.py"))
    assert lite_scripts == ["fetch_jobs.py", "rank_jobs.py", "screen_jobs.py"]
    for name in lite_scripts:
        assert (LITE / "scripts" / name).read_bytes() == (SCRIPTS / name).read_bytes(), name
    lite = _frontmatter(LITE / "SKILL.md")
    assert lite["name"] == "job-application-prioritizer"
    assert re.fullmatch(r"\d+\.\d+\.\d+", lite["version"])
    text = (LITE / "SKILL.md").read_text(encoding="utf-8").lower()
    assert "track_jobs" not in text and "tailor_brief" not in text
    assert "github.com" not in text and "streamlit" not in text
