"""Rank screened job listings against a resume, entirely on this machine.

Local only: reads screened.json (written by screen_jobs.py, it carries the
resume text) and makes no network calls. The SBERT model all-MiniLM-L6-v2
must already be in the local cache; see the setup step in SKILL.md.

    python rank_jobs.py --jobs screened.json          # text report
    python rank_jobs.py --jobs screened.json --json   # JSON report

Score = 0.40 skill overlap + 0.30 meaning + 0.20 experience + 0.10 title.
Deterministic: same resume and listings, same output.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import numpy as np  # noqa: E402

MODEL = "all-MiniLM-L6-v2"
WEIGHTS = (0.40, 0.30, 0.20, 0.10)
TIER_LABELS = {1: "Top priority", 2: "Good fit, learn a skill", 3: "Needs a few skills"}
COMPANY_CAP = 2
GENERIC_SKILLS = frozenset({"Excel", "Git", "Agile"})
NOTE = "Scores rank jobs for this resume. They are not hiring odds."

# name | effort weeks + demand (H/M/L) | aliases | case-sensitive aliases
SKILLS = """
Python|6H|python3,python 3|
Java|8H|java 8,java 11,java 17,core java|
JavaScript|6H|js,ecmascript,es6,es6+|
TypeScript|3H||
C|8M|c language,c programming,ansi c|C
C++|12M|cpp,c plus plus|
C#|8M|csharp,c sharp|
Go|6M|golang,go language,go lang|Go
Bash|2M|shell scripting,bash scripting,shell script,shell scripts|
SQL|3H|t-sql,pl/sql,sql queries|
HTML|1H|html5|
CSS|2H|css3,scss,sass|
React|2H|react.js,reactjs,react js|React
React Native|4M||
Angular|5M|angularjs,angular.js|
Vue.js|3M|vue,vuejs,vue js|
Next.js|2H|nextjs,next js|
Redux|1M|redux toolkit|
Tailwind CSS|1M|tailwind,tailwindcss|
Webpack|2L||
Figma|2M||
Node.js|3H|nodejs,node js|
Express.js|2M|expressjs,express js|Express
Django|4M|django rest framework,drf|
Flask|2M||
FastAPI|2M|fast api|
Spring Boot|6H|spring framework,springboot|Spring
REST APIs|2H|rest api,restful,restful api,restful apis,restful api design,restful services|REST
GraphQL|2M||
gRPC|2L||
Microservices|6M|microservice,microservices architecture,microservice architecture|
PostgreSQL|3H|postgres,postgresql database|
MySQL|2M||
MongoDB|2M|mongo|
Redis|1M||
NoSQL|2M||
Snowflake|3M||
BigQuery|2M|google bigquery,big query|
Apache Kafka|4M|kafka|
RabbitMQ|2L|rabbit mq|
AWS|8H|amazon web services,aws ec2,ec2,aws lambda,aws s3,sagemaker,aws sagemaker|
Azure|8M|microsoft azure|
GCP|8M|google cloud,google cloud platform|
Docker|2H|docker compose,docker containers,containerization|
Kubernetes|12H|k8s|
Terraform|4M||
Jenkins|2L||
GitHub Actions|1M||
CI/CD|2H|ci cd,cicd,ci/cd pipelines,continuous integration,continuous deployment,continuous delivery|
Git|1H|github,gitlab,bitbucket|
Linux|4H|unix,ubuntu|
Pandas|2H||
NumPy|1H||
Apache Spark|6M|pyspark,spark sql|Spark
Apache Airflow|3M|airflow|
ETL|4M|etl pipelines,elt|
Tableau|2M||
Power BI|2H|powerbi,microsoft power bi|
Looker|2L|looker studio,google data studio|
Excel|1H|microsoft excel,ms excel,advanced excel|Excel
Google Analytics|1L||
Data Visualization|2M|data visualisation,data viz|
Statistics|8H|statistical analysis,statistical modeling,statistical modelling,hypothesis testing|
A/B Testing|2M|ab testing,a/b tests,split testing|
Machine Learning|12H||ML
Deep Learning|10M||
Neural Networks|6M|neural network,artificial neural networks|
Natural Language Processing|8M|nlp|
Computer Vision|8M||
PyTorch|4H||
TensorFlow|4M|tensor flow,tf2|
scikit-learn|2H|sklearn,scikit learn|
BERT|2L||
CNN|2L|cnns,convolutional neural network,convolutional neural networks|
LLMs|4H|llm,large language model,large language models|
RAG|2H|retrieval augmented generation,retrieval-augmented generation|RAG
MLOps|8M|ml ops|
MLflow|1L||
OpenCV|2L|open cv|
YOLO|2L|yolov5,yolov8|YOLO
Embedded Systems|12M|embedded system,embedded software,embedded development|
Microcontrollers|6M|microcontroller,mcu,mcus|
RTOS|6L|freertos,real-time operating system,real-time operating systems|
Firmware Development|10M|firmware|
ARM|6L|arm cortex,arm cortex-m|ARM
PCB Design|8L|pcb,pcb layout|
IoT|6M|internet of things|
pytest|1M|py.test|
Jest|1M||Jest
Cypress|2L||
Playwright|2M||
Unit Testing|1H|unit tests,unit test|
Android|10M|android development|
iOS|10M|ios development|
Flutter|6M|dart|
Data Structures and Algorithms|12H|data structures,data structures & algorithms,dsa|
Object-Oriented Programming|4H|oop,oops,object oriented programming,object-oriented design|
System Design|8H||
Distributed Systems|12M|distributed system,distributed computing|
Agile|1M|agile methodology,scrum,kanban|
"""

DEMAND = {"H": "High", "M": "Medium", "L": "Low"}
ALIASES: dict[str, tuple[list[str], list[str]]] = {}
META: dict[str, tuple[int, str]] = {}
for _line in SKILLS.strip().splitlines():
    _name, _meta, _al, _cs = _line.split("|")
    META[_name] = (int(_meta[:-1]), DEMAND[_meta[-1]])
    ALIASES[_name] = ([a for a in _al.split(",") if a], [a for a in _cs.split(",") if a])


# --- Skill extraction -------------------------------------------------------
_EXCLUDE = {
    "Go": (None, re.compile(r"\s*-")),
    "C": (
        re.compile(
            r"(?:\b(?:grade|class|type|vitamin|section|level|tier|category|"
            r"option|appendix|figure|plan|part|group|phase|row|block|room)"
            r"\s*[:\-]?\s*|\bD\.)$",
            re.IGNORECASE,
        ),
        re.compile(r"\s*-\s*(?:suite|level)\b", re.IGNORECASE),
    ),
}


def _compile() -> list[tuple[re.Pattern[str], str, str | None]]:
    out = []
    for name, (aliases, case_sensitive) in ALIASES.items():
        surfaces = [(a, True) for a in case_sensitive]
        if name not in case_sensitive:
            surfaces.append((name, False))
        surfaces += [(a, False) for a in aliases]
        for surface, cs in surfaces:
            words = [w for w in re.split(r"[\s\-]+", surface.strip()) if w]
            right = r"(?![\w+#&])" + (r"(?!['’])" if cs and len(surface) == 1 else "")
            body = r"[\s\-]+".join(re.escape(w) for w in words)
            regex = re.compile(r"(?<![\w&])" + body + right, 0 if cs else re.IGNORECASE)
            out.append((regex, name, surface if cs and surface in _EXCLUDE else None))
    return out


_PATTERNS = _compile()


def extract_skills(text: str) -> list[str]:
    """Canonical skills in order of first mention; overlaps go to the longest match."""
    if not text or not text.strip():
        return []
    found = []
    for regex, name, excl in _PATTERNS:
        for m in regex.finditer(text):
            if excl is not None:
                before, after = _EXCLUDE[excl]
                if before is not None and before.search(text[max(0, m.start() - 20) : m.start()]):
                    continue
                if after is not None and after.match(text, m.end()):
                    continue
            found.append((m.start(), m.end(), name))
    found.sort(key=lambda c: (-(c[1] - c[0]), c[0], c[2]))
    kept: list[tuple[int, int, str]] = []
    for s, e, n in found:
        if all(e <= ks or s >= ke for ks, ke, _ in kept):
            kept.append((s, e, n))
    kept.sort(key=lambda c: (c[0], c[1]))
    return list(dict.fromkeys(n for _, _, n in kept))


# --- Experience ------------------------------------------------------------
def experience_fit(have: float | None, need: float | None) -> float:
    if need is None:
        return 1.0
    have = have or 0.0
    return 1.0 if have >= need else 0.5 if need - have <= 1.0 else 0.0


# --- Embeddings -------------------------------------------------------------
_model: Any = None


def _encode(texts: list[str]) -> np.ndarray:
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL)
    return np.asarray(_model.encode(texts))


def embed_long(text: str) -> np.ndarray:
    """Mean of 128-word windows (stride 64), normalised; short texts embed directly."""
    words = text.split()
    if len(words) <= 128:
        return _encode([text])[0]
    windows, start = [], 0
    while True:
        windows.append(" ".join(words[start : start + 128]))
        if start + 128 >= len(words):
            break
        start += 64
    mean = _encode(windows).mean(axis=0)
    norm = np.linalg.norm(mean)
    return mean / norm if norm else np.zeros_like(mean)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return 0.0 if na == 0 or nb == 0 else float(np.clip(a @ b / (na * nb), -1.0, 1.0))


def clip01(x: float | None) -> float:
    if x is None or x != x:
        return 0.0
    return max(0.0, min(1.0, float(x)))


def title_matches(title: str, job_titles: list[str]) -> list[float]:
    unique = [t for t in dict.fromkeys(t.strip() for t in job_titles) if t]
    if not title or not unique:
        return [0.0] * len(job_titles)
    mat = np.asarray(_encode([title] + unique), dtype=float)
    norms = np.linalg.norm(mat, axis=1)
    norms[norms == 0] = 1.0
    mat = mat / norms[:, None]
    cache = {t: clip01(float(s)) for t, s in zip(unique, mat[1:] @ mat[0], strict=True)}
    return [cache.get(t.strip(), 0.0) for t in job_titles]


# --- Tiers and skill advice -------------------------------------------------
def classify_tier(overlap: float, exp: float, n_required: int | None = None) -> int:
    if clip01(overlap) > 0.70 and clip01(exp) > 0.5 and (n_required is None or n_required >= 3):
        return 1
    return 3 if clip01(overlap) < 0.40 else 2


_VERDICTS = ["Quick win", "Worth it", "Worth it if relevant", "Nice to have", "Skip for now"]


def effort_card(skill: str) -> dict[str, Any]:
    known = {k.casefold(): k for k in META}.get(skill.strip().casefold())
    weeks, demand = META[known] if known else (4, "Medium")
    if demand == "High":
        verdict = _VERDICTS[0] if weeks < 4 else _VERDICTS[1]
    elif demand == "Low":
        verdict = _VERDICTS[3] if weeks < 4 else _VERDICTS[4]
    else:
        verdict = _VERDICTS[0] if weeks < 4 else _VERDICTS[2] if weeks <= 8 else _VERDICTS[4]
    return {
        "skill": known or skill.strip(),
        "effort_weeks": weeks,
        "demand": demand,
        "verdict": verdict,
        "estimated": known is None,
    }


def rank_missing(skills: list[str]) -> list[dict[str, Any]]:
    cards = [effort_card(s) for s in skills if s and s.strip()]
    order = {"High": 0, "Medium": 1, "Low": 2}
    cards.sort(
        key=lambda c: (
            _VERDICTS.index(c["verdict"]),
            c["effort_weeks"],
            order[c["demand"]],
            c["skill"].casefold(),
        )
    )
    return cards


def learn_url(skill: str) -> str:
    """Search link for learning a skill (query encoded like urllib's quote_plus)."""
    q = "".join(
        chr(b)
        if b < 128 and chr(b).isalnum() or chr(b) in "_.-~"
        else "+"
        if b == 32
        else f"%{b:02X}"
        for b in f"Learn {skill} fast".encode()
    )
    return "https://www.google.com/search?q=" + q


def skill_payoff(results: list[dict[str, Any]], limit: int = 6) -> list[dict[str, Any]]:
    """Missing skills ranked by how many shortlisted jobs they would move up a tier."""
    stats: dict[str, dict[str, Any]] = {}
    for job in results:
        matched, missing = job["matched_skills"], job["missing_skills"]
        n = job["n_required"]
        if not missing or n <= 0:
            continue
        for skill in missing:
            entry = stats.setdefault(skill, {"skill": skill, "jobs": 0, "upgrades": 0})
            entry["jobs"] += 1
            new_tier = classify_tier((len(matched) + 1) / n, job["experience_alignment"], n)
            if new_tier < job["tier"]:
                entry["upgrades"] += 1
    rows = [{**e, "effort_weeks": effort_card(e["skill"])["effort_weeks"]} for e in stats.values()]
    rows.sort(key=lambda r: (-r["upgrades"], -r["jobs"], r["effort_weeks"] or 99, r["skill"]))
    return rows[:limit]


# --- Ranking ----------------------------------------------------------------
def rank(
    resume: str,
    jobs: list[dict[str, Any]],
    top: int = 12,
    resume_years: float | None = None,
    resume_title: str = "",
) -> list[dict[str, Any]]:
    """Score, drop thin postings, sort by tier then score, cap 2 per company, keep top."""
    jobs = [j for j in jobs if (j.get("description_text") or "").strip()]
    if not jobs:
        return []
    resume_vec = embed_long(resume)
    resume_skills = set(extract_skills(resume))
    have = resume_years
    titles = title_matches(resume_title, [str(j.get("title") or "") for j in jobs])
    scored = []
    for job, title_score in zip(jobs, titles, strict=True):
        desc = job["description_text"]
        required = extract_skills(desc)
        matched = [s for s in required if s in resume_skills]
        missing = [s for s in required if s not in resume_skills]
        if len({s for s in required if s not in GENERIC_SKILLS}) < 2:
            continue
        overlap = len(matched) / len(required)
        semantic = clip01(cosine(resume_vec, embed_long(desc)))
        exp = experience_fit(have, job.get("required_years"))
        parts = (overlap, semantic, exp, title_score)
        score = sum(w * clip01(p) for w, p in zip(WEIGHTS, parts, strict=True))
        tier = classify_tier(overlap, exp, len(required))
        scored.append((tier, -score, job, parts, matched, missing, exp))
    scored.sort(key=lambda s: (s[0], s[1]))
    out: list[dict[str, Any]] = []
    per_company: dict[str, int] = {}
    for tier, neg, job, parts, matched, missing, exp in scored:
        key = (job.get("company") or "").strip().casefold()
        if per_company.get(key, 0) >= COMPANY_CAP:
            continue
        per_company[key] = per_company.get(key, 0) + 1
        out.append(
            {
                "id": job.get("id"),
                "title": job.get("title"),
                "company": job.get("company"),
                "url": job.get("url"),
                "source": job.get("source"),
                "hybrid_score": round(-neg, 4),
                "skill_overlap": round(parts[0], 4),
                "semantic_score": round(parts[1], 4),
                "experience_alignment": exp,
                "title_match": round(parts[3], 4),
                "tier": tier,
                "tier_label": TIER_LABELS[tier],
                "matched_skills": matched,
                "missing_skills": missing,
                "n_required": len(matched) + len(missing),
            }
        )
        if len(out) >= top:
            break
    return out


def _r(x: Any) -> float | None:
    return None if x is None else round(float(x), 3)


def build_report(resume: str, screened: dict[str, Any], top: int) -> dict[str, Any]:
    results = rank(
        resume,
        list(screened.get("jobs") or []),
        top,
        screened.get("resume_years"),
        str(screened.get("resume_title") or ""),
    )
    tiers = {str(t): sum(r["tier"] == t for r in results) for t in (1, 2, 3)}
    jobs = []
    for i, r in enumerate(results, 1):
        jobs.append(
            {
                "rank": i,
                "tier": r["tier"],
                "tier_label": r["tier_label"],
                "title": r["title"],
                "company": r["company"],
                "url": r["url"],
                "source": r["source"],
                "score": _r(r["hybrid_score"]),
                "parts": {
                    "skill_overlap": _r(r["skill_overlap"]),
                    "semantic": _r(r["semantic_score"]),
                    "experience": _r(r["experience_alignment"]),
                    "title_match": _r(r["title_match"]),
                },
                "matched_skills": r["matched_skills"],
                "missing_skills": [
                    {"skill": s, "learn": learn_url(s)} for s in r["missing_skills"]
                ],
                "effort_chance": rank_missing(r["missing_skills"]),
            }
        )
    return {
        "stats": {
            "scanned": screened.get("scanned", len(screened.get("jobs") or [])),
            "passed_screening": screened.get("passed_screening"),
            "shortlisted": len(results),
            "tier_counts": tiers,
        },
        "jobs": jobs,
        "best_skills_to_learn": [
            {
                "skill": p["skill"],
                "jobs_asking": p["jobs"],
                "moves_up_a_tier": p["upgrades"],
                "effort_weeks": p["effort_weeks"],
                "learn": learn_url(p["skill"]),
            }
            for p in skill_payoff(results)
        ],
        "note": NOTE,
        "feed": screened.get("feed") or {},
    }


def render_text(report: dict[str, Any]) -> str:
    s = report["stats"]
    lines = [
        f"Scanned {s['scanned']} listings, {s['passed_screening']} passed screening, "
        f"{s['shortlisted']} shortlisted.",
        "",
    ]
    for job in report["jobs"]:
        lines.append(
            f"{job['rank']:>2}. [Tier {job['tier']}] {job['title']} at {job['company']}"
            f"  score {job['score']}"
        )
        if job["matched_skills"]:
            lines.append(f"    have: {', '.join(job['matched_skills'])}")
        if job["missing_skills"]:
            lines.append(f"    missing: {', '.join(m['skill'] for m in job['missing_skills'])}")
        lines.append(f"    {job['url']}")
    if report["best_skills_to_learn"]:
        best = report["best_skills_to_learn"][0]
        lines += ["", f"Best skill to learn next: {best['skill']} ({best['learn']})"]
    return "\n".join(lines + ["", report["note"]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--jobs", default="screened.json", type=Path, help="screen_jobs.py output")
    parser.add_argument("--top", type=int, default=12, help="jobs to return (default 12)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    try:
        screened = json.loads(args.jobs.read_text(encoding="utf-8"))
        resume = str(screened["resume_text"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: unreadable screened file ({exc!r}); run screen_jobs.py", file=sys.stderr)
        return 2
    try:
        with contextlib.redirect_stdout(sys.stderr):
            report = build_report(resume, screened, max(1, args.top))
    except OSError as exc:
        print(
            f"error: the {MODEL} model is not in the local cache ({exc}). "
            "Run the one-time model download from SKILL.md setup, then retry.",
            file=sys.stderr,
        )
        return 4
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else render_text(report))
    return 0 if report["jobs"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
