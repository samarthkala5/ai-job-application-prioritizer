"""Fetch today's remote job listings from three public job boards.

Network only: this script reads no local files. It calls the public,
keyless APIs of Arbeitnow, Remotive and Jobicy, cleans the HTML out of each
posting and writes one JSON file for screen_jobs.py.

    python fetch_jobs.py                 # writes ./jobs.json
    python fetch_jobs.py --out /tmp/jobs.json --max 200

Standard library only. A board that fails or times out is skipped and
named on stderr; the exit code is 3 only when every board failed.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any
from urllib.request import Request, urlopen

ARBEITNOW = "https://www.arbeitnow.com/api/job-board-api"
REMOTIVE = "https://remotive.com/api/remote-jobs"
JOBICY = "https://jobicy.com/api/v2/remote-jobs"
HEADERS = {"User-Agent": "JobFeed/1.0"}
NOT_LISTED = "Company not listed"

_ROLE_NOUN = re.compile(
    r"\b(?:engineers?|developers?|programmers?|scientists?|analysts?|designers?|"
    r"managers?|architects?|specialists?|consultants?|technicians?|interns?|"
    r"internship|werkstudent\w*|praktikant\w*)\b|\((?:m/w/d|m/f/d|f/m/d|w/m/d|gn)\)",
    re.IGNORECASE,
)
_LEGAL_SUFFIX = re.compile(
    r"\b(?:gmbh|ag|se|kg|ug|inc|llc|ltd|limited|plc|bv|b\.v|sas|sarl|s\.a|sa|"
    r"srl|oy|ab|as|aps|corp|corporation|co|group|gruppe)\b\.?",
    re.IGNORECASE,
)
_ABOUT = re.compile(
    r"^\s*About\s+(?:Us|the\s+Company)\s*:?\s+"
    r"(?P<name>[A-Z0-9][\w&.'-]*(?:\s+[A-Z0-9][\w&.'-]*){0,3})\s+(?:is|are)\b"
)


def strip_html(raw: str, unescape: bool = False) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    if unescape:
        text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _looks_like_role(company: str, title: str = "") -> bool:
    company = (company or "").strip()
    if not company:
        return False
    if title and company.casefold() == title.strip().casefold():
        return True
    return bool(_ROLE_NOUN.search(company)) and not _LEGAL_SUFFIX.search(company)


def clean_company(company: str, title: str, description: str) -> str:
    """Keep the company name unless it reads like a job title."""
    company = (company or "").strip()
    if not _looks_like_role(company, title):
        return company
    m = _ABOUT.match(description or "")
    if m and not _looks_like_role(m.group("name"), title):
        return m.group("name")
    return NOT_LISTED


def _text(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value if v)
    return "" if value is None else str(value)


def _get(url: str, timeout: float) -> dict[str, Any]:
    with urlopen(Request(url, headers=HEADERS), timeout=timeout) as resp:
        if resp.status != 200:
            return {}
        return json.loads(resp.read().decode("utf-8"))


def _job(source: str, native: str, **fields: Any) -> dict[str, Any]:
    job = {
        "id": f"{source}:{native}",
        "source": source,
        "title": "",
        "company": "",
        "location_text": "",
        "remote": True,
        "country_hint": "",
        "description_text": "",
        "url": "",
        "apply_url": "",
        "posted_at": "",
        "employment_type": "",
        "salary": "",
        "category": "",
    }
    job.update(fields)
    return job


def arbeitnow(limit: int, timeout: float) -> list[dict[str, Any]]:
    out = []
    for item in (_get(ARBEITNOW, timeout).get("data") or [])[:limit]:
        title = item.get("title", "")
        desc = strip_html(item.get("description", ""))
        out.append(
            _job(
                "arbeitnow",
                item.get("slug", ""),
                title=title,
                company=clean_company(item.get("company_name", ""), title, desc),
                location_text=item.get("location", ""),
                remote=bool(item.get("remote", False)),
                country_hint=item.get("country", ""),
                description_text=desc,
                url=item.get("url", ""),
                apply_url=item.get("application_url", ""),
                posted_at=item.get("created_at", ""),
                employment_type=", ".join(item.get("job_types") or []),
                salary=item.get("salary", ""),
                category=", ".join(str(t) for t in (item.get("tags") or []) if t),
            )
        )
    return out


def remotive(limit: int, timeout: float) -> list[dict[str, Any]]:
    out = []
    for item in (_get(REMOTIVE, timeout).get("jobs") or [])[:limit]:
        title = item.get("title", "")
        desc = strip_html(item.get("description", ""))
        url = item.get("url", "")
        out.append(
            _job(
                "remotive",
                str(item.get("id", "")),
                title=title,
                company=clean_company(item.get("company_name", ""), title, desc),
                location_text=item.get("candidate_required_location", ""),
                description_text=desc,
                url=url,
                apply_url=url,
                posted_at=item.get("publication_date", ""),
                employment_type=item.get("job_type", ""),
                salary=item.get("salary", ""),
                category=str(item.get("category") or ""),
            )
        )
    return out


def jobicy(limit: int, timeout: float) -> list[dict[str, Any]]:
    count = max(1, min(limit, 100))
    out = []
    for item in (_get(f"{JOBICY}?count={count}", timeout).get("jobs") or [])[:limit]:
        title = strip_html(_text(item.get("jobTitle")), True)
        if not title:
            continue
        desc = strip_html(_text(item.get("jobDescription")) or _text(item.get("jobExcerpt")), True)
        low, high = item.get("annualSalaryMin"), item.get("annualSalaryMax")
        salary = f"{low}-{high} {item.get('salaryCurrency') or ''}".strip() if low and high else ""
        url = _text(item.get("url"))
        out.append(
            _job(
                "jobicy",
                str(item.get("id", "")),
                title=title,
                company=clean_company(
                    strip_html(_text(item.get("companyName")), True), title, desc
                ),
                location_text=_text(item.get("jobGeo")),
                description_text=desc,
                url=url,
                apply_url=url,
                posted_at=_text(item.get("pubDate")),
                employment_type=_text(item.get("jobType")),
                salary=salary,
                category=strip_html(_text(item.get("jobIndustry")), True),
            )
        )
    return out


BOARDS = {"arbeitnow": arbeitnow, "remotive": remotive, "jobicy": jobicy}


def fetch_all(limit: int, timeout: float) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Fetch every board in parallel. A failing board contributes nothing."""
    results: dict[str, list[dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=len(BOARDS)) as pool:
        futures = {name: pool.submit(fn, limit, timeout) for name, fn in BOARDS.items()}
        for name, future in futures.items():
            try:
                results[name] = list(future.result(timeout=timeout + 5))
            except Exception as exc:  # one board down must not stop the others
                print(f"{name}: failed ({type(exc).__name__})", file=sys.stderr)
                results[name] = []
    jobs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for name in BOARDS:
        for job in results[name]:
            if job["id"] not in seen:
                seen.add(job["id"])
                jobs.append(job)
    return jobs, {name: len(results[name]) for name in BOARDS}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default="jobs.json", help="output file (default ./jobs.json)")
    parser.add_argument("--max", type=int, default=200, help="listings per board (default 200)")
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds per board")
    args = parser.parse_args(argv)

    jobs, per_source = fetch_all(max(1, args.max), max(1.0, args.timeout))
    failed = [name for name, n in per_source.items() if n == 0]
    for name, n in per_source.items():
        print(f"{name}: {n} listings", file=sys.stderr)
    feed = {
        "source": "live",
        "fetched_at": datetime.now(UTC).isoformat(),
        "per_source": per_source,
        "warning": f"No listings from: {', '.join(failed)}." if failed else None,
        "jobs": jobs,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False)
    print(f"Wrote {len(jobs)} listings to {args.out}", file=sys.stderr)
    return 0 if jobs else 3


if __name__ == "__main__":
    raise SystemExit(main())
