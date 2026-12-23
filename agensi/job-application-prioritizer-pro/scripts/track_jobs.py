"""Remember jobs between runs: what's new, what moved, and your applications.

Local only: reads and writes one JSON state file (default ./tracker.json) and
the report rank_jobs.py printed. Standard library only, no network calls.

    python track_jobs.py diff --report ranked.json          # new and moved jobs
    python track_jobs.py set --report ranked.json --job 2 --status applied
    python track_jobs.py set --job https://... --status interview --note "Call Tue"
    python track_jobs.py list --due                         # follow-ups due today
    python track_jobs.py export --csv applications.csv

Statuses: saved, applied, interview, offer, rejected, closed. Marking a job
applied sets a follow-up 7 days out unless --follow-up gives a date.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

STATUSES = ("saved", "applied", "interview", "offer", "rejected", "closed")
OPEN_STATUSES = ("saved", "applied", "interview")
FOLLOW_UP_DAYS = 7
CSV_FIELDS = ("company", "title", "url", "status", "applied_on", "follow_up", "tier", "note")


def job_key(job: dict[str, Any]) -> str:
    """Stable identity for a listing: its URL, else company + title."""
    url = str(job.get("url") or "").strip()
    if url:
        return url.split("#")[0].rstrip("/")
    name = f"{job.get('company') or ''}|{job.get('title') or ''}".casefold()
    return re.sub(r"\s+", " ", name).strip()


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"version": 1, "runs": [], "seen": {}, "applications": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    for field, empty in (("runs", []), ("seen", {}), ("applications", {})):
        state.setdefault(field, empty)
    return state


def save_state(path: Path, state: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def load_report(path: Path) -> dict[str, Any]:
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report.get("jobs"), list):
        raise ValueError("not a rank_jobs.py --json report")
    return report


# --- diff ---------------------------------------------------------------------
def diff(state: dict[str, Any], report: dict[str, Any], today: date) -> dict[str, Any]:
    """Compare this run's shortlist with every earlier run, then remember it."""
    seen: dict[str, Any] = state["seen"]
    previous = set(state["runs"][-1]["keys"]) if state["runs"] else set()
    first_run = not state["runs"]
    out: dict[str, list[dict[str, Any]]] = {"new": [], "moved_up": [], "moved_down": []}
    out["unchanged"] = []
    keys = []
    for job in report["jobs"]:
        key = job_key(job)
        keys.append(key)
        brief = {
            "rank": job.get("rank"),
            "tier": job.get("tier"),
            "title": job.get("title"),
            "company": job.get("company"),
            "url": job.get("url"),
        }
        if key in state["applications"]:
            brief["status"] = state["applications"][key]["status"]
        old = seen.get(key)
        if old is None:
            out["new"].append(brief)
        elif job.get("tier") < old["tier"]:
            out["moved_up"].append({**brief, "was_tier": old["tier"]})
        elif job.get("tier") > old["tier"]:
            out["moved_down"].append({**brief, "was_tier": old["tier"]})
        else:
            out["unchanged"].append(brief)
        seen[key] = {
            "title": job.get("title"),
            "company": job.get("company"),
            "url": job.get("url"),
            "tier": job.get("tier"),
            "first_seen": old["first_seen"] if old else today.isoformat(),
            "last_seen": today.isoformat(),
        }
    gone = [
        {"title": seen[k]["title"], "company": seen[k]["company"], "url": seen[k]["url"]}
        for k in sorted(previous - set(keys))
        if k in seen
    ]
    state["runs"].append({"date": today.isoformat(), "keys": keys})
    state["runs"] = state["runs"][-30:]
    return {
        "first_run": first_run,
        "last_run": None if first_run else state["runs"][-2]["date"],
        **out,
        "dropped_off": gone,
    }


def render_diff(result: dict[str, Any]) -> str:
    if result["first_run"]:
        return f"First run: {len(result['new'])} jobs remembered. Next run shows what changed."
    lines = [f"Since {result['last_run']}:"]
    for label, field in (
        ("New", "new"),
        ("Moved up a tier", "moved_up"),
        ("Moved down a tier", "moved_down"),
    ):
        for j in result[field]:
            lines.append(f"  {label}: [Tier {j['tier']}] {j['title']} at {j['company']}")
    for j in result["dropped_off"]:
        lines.append(f"  Off the shortlist: {j['title']} at {j['company']}")
    if len(lines) == 1:
        lines.append("  Nothing new. Same shortlist as last time.")
    return "\n".join(lines)


# --- applications -------------------------------------------------------------
def resolve_job(arg: str, report: dict[str, Any] | None, state: dict[str, Any]) -> dict[str, Any]:
    """--job is a rank number from the report, or a URL."""
    if arg.isdigit():
        if report is None:
            raise ValueError("--job as a rank number needs --report")
        for job in report["jobs"]:
            if job.get("rank") == int(arg):
                return job
        raise ValueError(f"no job with rank {arg} in the report")
    key = job_key({"url": arg})
    for source in (state["applications"], state["seen"]):
        if key in source:
            return {**source[key], "url": source[key].get("url") or arg}
    if report is not None:
        for job in report["jobs"]:
            if job_key(job) == key:
                return job
    return {"url": arg, "title": "", "company": ""}


def set_status(
    state: dict[str, Any],
    job: dict[str, Any],
    status: str,
    today: date,
    note: str | None = None,
    follow_up: str | None = None,
) -> dict[str, Any]:
    key = job_key(job)
    entry = state["applications"].get(key) or {
        "title": job.get("title") or "",
        "company": job.get("company") or "",
        "url": job.get("url") or "",
        "tier": job.get("tier"),
        "applied_on": None,
        "follow_up": None,
        "note": "",
    }
    entry["status"] = status
    if status == "applied" and not entry["applied_on"]:
        entry["applied_on"] = today.isoformat()
        entry["follow_up"] = (today + timedelta(days=FOLLOW_UP_DAYS)).isoformat()
    if status not in OPEN_STATUSES:
        entry["follow_up"] = None
    if follow_up:
        entry["follow_up"] = date.fromisoformat(follow_up).isoformat()
    if note:
        entry["note"] = note
    entry["updated"] = today.isoformat()
    state["applications"][key] = entry
    return entry


def list_applications(state: dict[str, Any], today: date, due_only: bool) -> list[dict[str, Any]]:
    rows = []
    for key, entry in state["applications"].items():
        due = bool(entry.get("follow_up")) and entry["follow_up"] <= today.isoformat()
        if due_only and not (due and entry["status"] in OPEN_STATUSES):
            continue
        rows.append({**entry, "key": key, "follow_up_due": due})
    rows.sort(key=lambda r: (not r["follow_up_due"], r.get("follow_up") or "9999", r["company"]))
    return rows


def render_list(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "No applications tracked yet."
    lines = []
    for r in rows:
        flag = "  FOLLOW UP" if r["follow_up_due"] else ""
        when = f", follow up {r['follow_up']}" if r.get("follow_up") else ""
        lines.append(f"[{r['status']}] {r['title']} at {r['company']}{when}{flag}")
        if r.get("note"):
            lines.append(f"    note: {r['note']}")
    return "\n".join(lines)


def _csv_safe(value: Any) -> Any:
    """Titles come from outside job boards. A leading = + - @ would run as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def export_csv(state: dict[str, Any], path: Path) -> int:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for entry in state["applications"].values():
            writer.writerow({k: _csv_safe(entry.get(k) or "") for k in CSV_FIELDS})
    return len(state["applications"])


# --- CLI ----------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--state", type=Path, default=Path("tracker.json"), help="state file")
    parser.add_argument("--today", help="override today's date (YYYY-MM-DD), for testing")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_diff = sub.add_parser("diff", help="what is new since the last run")
    p_diff.add_argument("--report", type=Path, required=True)
    p_diff.add_argument("--no-save", action="store_true", help="compare without remembering")
    p_set = sub.add_parser("set", help="record an application status")
    p_set.add_argument("--job", required=True, help="rank number from --report, or the job URL")
    p_set.add_argument("--status", required=True, choices=STATUSES)
    p_set.add_argument("--report", type=Path)
    p_set.add_argument("--note")
    p_set.add_argument("--follow-up", help="YYYY-MM-DD")
    p_list = sub.add_parser("list", help="tracked applications")
    p_list.add_argument("--due", action="store_true", help="only follow-ups due today or earlier")
    p_exp = sub.add_parser("export", help="write applications to CSV")
    p_exp.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        today = date.fromisoformat(args.today) if args.today else date.today()
        state = load_state(args.state)
        report = load_report(args.report) if getattr(args, "report", None) else None
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.cmd == "diff":
        result = diff(state, report, today)
        if not args.no_save:
            save_state(args.state, state)
        text = render_diff(result)
        print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else text)
        return 0
    if args.cmd == "set":
        try:
            job = resolve_job(args.job, report, state)
            entry = set_status(state, job, args.status, today, args.note, args.follow_up)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        save_state(args.state, state)
        print(
            json.dumps(entry, indent=2, ensure_ascii=False)
            if args.json
            else render_list([{**entry, "follow_up_due": False}])
        )
        return 0
    if args.cmd == "list":
        rows = list_applications(state, today, args.due)
        print(json.dumps(rows, indent=2, ensure_ascii=False) if args.json else render_list(rows))
        return 0
    count = export_csv(state, args.csv)
    print(f"Wrote {count} applications to {args.csv}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
