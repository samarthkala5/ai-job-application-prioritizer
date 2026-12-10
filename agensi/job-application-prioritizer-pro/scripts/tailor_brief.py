"""Build an evidence brief for tailoring a resume to each top job.

Local only: reads screened.json (resume text and job descriptions, written by
screen_jobs.py) and ranked.json (rank_jobs.py --json). No network calls.
Standard library only.

    python tailor_brief.py --screened screened.json --report ranked.json
    python tailor_brief.py --screened screened.json --report ranked.json --job 3

For each Tier 1 job (or the job ranks given with --job) it lists:
- the resume lines that already prove each matched skill (the only facts a
  rewritten bullet may use),
- the job's own sentences that name those skills (the words to mirror),
- the missing skills, which must never be claimed.
The agent writes the bullets and the cover note from this brief.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

MAX_EVIDENCE = 3
MAX_ASKS = 6

# name | aliases | case-sensitive aliases (same list rank_jobs.py matches on)
SKILLS = """
Python|python3,python 3|
Java|java 8,java 11,java 17,core java|
JavaScript|js,ecmascript,es6,es6+|
TypeScript||
C|c language,c programming,ansi c|C
C++|cpp,c plus plus|
C#|csharp,c sharp|
Go|golang,go language,go lang|Go
Bash|shell scripting,bash scripting,shell script,shell scripts|
SQL|t-sql,pl/sql,sql queries|
HTML|html5|
CSS|css3,scss,sass|
React|react.js,reactjs,react js|React
React Native||
Angular|angularjs,angular.js|
Vue.js|vue,vuejs,vue js|
Next.js|nextjs,next js|
Redux|redux toolkit|
Tailwind CSS|tailwind,tailwindcss|
Webpack||
Figma||
Node.js|nodejs,node js|
Express.js|expressjs,express js|Express
Django|django rest framework,drf|
Flask||
FastAPI|fast api|
Spring Boot|spring framework,springboot|Spring
REST APIs|rest api,restful,restful api,restful apis,restful api design,restful services|REST
GraphQL||
gRPC||
Microservices|microservice,microservices architecture,microservice architecture|
PostgreSQL|postgres,postgresql database|
MySQL||
MongoDB|mongo|
Redis||
NoSQL||
Snowflake||
BigQuery|google bigquery,big query|
Apache Kafka|kafka|
RabbitMQ|rabbit mq|
AWS|amazon web services,aws ec2,ec2,aws lambda,aws s3,sagemaker,aws sagemaker|
Azure|microsoft azure|
GCP|google cloud,google cloud platform|
Docker|docker compose,docker containers,containerization|
Kubernetes|k8s|
Terraform||
Jenkins||
GitHub Actions||
CI/CD|ci cd,cicd,ci/cd pipelines,continuous integration,continuous deployment,continuous delivery|
Git|github,gitlab,bitbucket|
Linux|unix,ubuntu|
Pandas||
NumPy||
Apache Spark|pyspark,spark sql|Spark
Apache Airflow|airflow|
ETL|etl pipelines,elt|
Tableau||
Power BI|powerbi,microsoft power bi|
Looker|looker studio,google data studio|
Excel|microsoft excel,ms excel,advanced excel|Excel
Google Analytics||
Data Visualization|data visualisation,data viz|
Statistics|statistical analysis,statistical modeling,statistical modelling,hypothesis testing|
A/B Testing|ab testing,a/b tests,split testing|
Machine Learning||ML
Deep Learning||
Neural Networks|neural network,artificial neural networks|
Natural Language Processing|nlp|
Computer Vision||
PyTorch||
TensorFlow|tensor flow,tf2|
scikit-learn|sklearn,scikit learn|
BERT||
CNN|cnns,convolutional neural network,convolutional neural networks|
LLMs|llm,large language model,large language models|
RAG|retrieval augmented generation,retrieval-augmented generation|RAG
MLOps|ml ops|
MLflow||
OpenCV|open cv|
YOLO|yolov5,yolov8|YOLO
Embedded Systems|embedded system,embedded software,embedded development|
Microcontrollers|microcontroller,mcu,mcus|
RTOS|freertos,real-time operating system,real-time operating systems|
Firmware Development|firmware|
ARM|arm cortex,arm cortex-m|ARM
PCB Design|pcb,pcb layout|
IoT|internet of things|
pytest|py.test|
Jest||Jest
Cypress||
Playwright||
Unit Testing|unit tests,unit test|
Android|android development|
iOS|ios development|
Flutter|dart|
Data Structures and Algorithms|data structures,data structures & algorithms,dsa|
Object-Oriented Programming|oop,oops,object oriented programming,object-oriented design|
System Design||
Distributed Systems|distributed system,distributed computing|
Agile|agile methodology,scrum,kanban|
"""


def _aliases() -> dict[str, tuple[list[str], list[str]]]:
    table: dict[str, tuple[list[str], list[str]]] = {}
    for line in SKILLS.strip().splitlines():
        name, aliases, case_sensitive = (line.split("|") + ["", ""])[:3]
        loose = [a for a in aliases.split(",") if a]
        strict = [a for a in case_sensitive.split(",") if a]
        if name not in strict:
            loose.append(name)
        table[name] = (loose, strict)
    return table


ALIASES = _aliases()


def _pattern(term: str) -> str:
    return r"(?<![A-Za-z0-9+#])" + re.escape(term) + r"(?![A-Za-z0-9+#])"


def skill_regex(skill: str) -> re.Pattern[str]:
    """Matches a skill by its name or any alias, word-bounded."""
    loose, strict = ALIASES.get(skill, ([skill], []))
    parts = [f"(?i:{_pattern(t)})" for t in loose] + [_pattern(t) for t in strict]
    return re.compile("|".join(parts))


def resume_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"^[\s\-*\u2022\u25cf\u25aa]+", "", raw).strip()
        if len(line) >= 3:
            lines.append(line)
    return lines


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip(" -*\u2022") for p in parts if 15 <= len(p.strip()) <= 400]


def is_list_line(line: str) -> bool:
    """A skills-section line ("Languages: Python, SQL"), not a sentence of proof."""
    head, sep, tail = line.partition(":")
    if sep and len(head) <= 30 and tail.count(",") >= 1:
        return True
    words = len(line.split())
    return line.count(",") >= 2 and line.count(",") >= words / 4


def evidence_for(skill: str, lines: list[str]) -> list[str]:
    """Sentence-like resume lines that use the skill, longest first."""
    rx = skill_regex(skill)
    hits = [line for line in lines if rx.search(line) and not is_list_line(line)]
    hits.sort(key=lambda line: -len(line))
    return hits[:MAX_EVIDENCE]


def job_asks(description: str, skills: list[str]) -> list[str]:
    patterns = [skill_regex(s) for s in skills]
    out: list[str] = []
    for sentence in sentences(description):
        if any(p.search(sentence) for p in patterns) and sentence not in out:
            out.append(sentence)
        if len(out) >= MAX_ASKS:
            break
    return out


def _key(job: dict[str, Any]) -> str:
    return str(job.get("url") or "").split("#")[0].rstrip("/") or str(job.get("id") or "")


def build_brief(
    screened: dict[str, Any], report: dict[str, Any], ranks: list[int] | None = None
) -> dict[str, Any]:
    descriptions = {_key(j): j.get("description_text") or "" for j in screened.get("jobs") or []}
    lines = resume_lines(str(screened.get("resume_text") or ""))
    if ranks:
        targets = [j for j in report["jobs"] if j.get("rank") in ranks]
    else:
        targets = [j for j in report["jobs"] if j.get("tier") == 1]
    briefs = []
    for job in targets:
        matched = list(job.get("matched_skills") or [])
        raw_missing = job.get("missing_skills") or []
        missing = [m["skill"] if isinstance(m, dict) else m for m in raw_missing]
        evidence = {s: evidence_for(s, lines) for s in matched}
        briefs.append(
            {
                "rank": job.get("rank"),
                "tier": job.get("tier"),
                "title": job.get("title"),
                "company": job.get("company"),
                "url": job.get("url"),
                "matched_skills": matched,
                "resume_evidence": evidence,
                "listed_only": [s for s, ev in evidence.items() if not ev],
                "job_asks": job_asks(descriptions.get(_key(job), ""), matched + missing),
                "do_not_claim": missing,
            }
        )
    return {
        "resume_title": screened.get("resume_title") or "",
        "jobs": briefs,
        "rules": [
            "Rewrite only facts found in resume_evidence. Never add a tool, number or employer.",
            "Mirror the wording of job_asks where the resume fact supports it.",
            "Never claim a skill in do_not_claim. Say it is being learned, if at all.",
            "A skill in listed_only appears only in a skills list: keep it there, no new bullet.",
        ],
    }


def render_text(brief: dict[str, Any]) -> str:
    if not brief["jobs"]:
        return "No Tier 1 jobs in this report. Pass --job with rank numbers to pick some."
    out = []
    for job in brief["jobs"]:
        out.append(f"#{job['rank']} {job['title']} at {job['company']}")
        for skill, ev in job["resume_evidence"].items():
            out.append(f"  {skill}: " + (" | ".join(ev) if ev else "(skills list only, no bullet)"))
        if job["do_not_claim"]:
            out.append("  do not claim: " + ", ".join(job["do_not_claim"]))
        for ask in job["job_asks"]:
            out.append(f"  they ask: {ask}")
        out.append("")
    return "\n".join(out + brief["rules"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--screened", type=Path, default=Path("screened.json"))
    parser.add_argument("--report", type=Path, default=Path("ranked.json"))
    parser.add_argument("--job", type=int, action="append", help="rank number; repeat for more")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    try:
        screened = json.loads(args.screened.read_text(encoding="utf-8"))
        report = json.loads(args.report.read_text(encoding="utf-8"))
        brief = build_brief(screened, report, args.job)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: {exc!r}", file=sys.stderr)
        return 2
    print(json.dumps(brief, indent=2, ensure_ascii=False) if args.json else render_text(brief))
    return 0 if brief["jobs"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
