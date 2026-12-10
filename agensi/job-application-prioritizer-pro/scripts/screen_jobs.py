"""Screen fetched listings against a resume, before the slower ranking step.

Local only: reads the resume and jobs.json, makes no network calls. The
output file holds the resume text for rank_jobs.py; it stays on this machine.

    python screen_jobs.py --resume resume.pdf --jobs jobs.json --out screened.json

Steps: drop duplicate postings (same company, title and location, or
descriptions with TF-IDF cosine above 0.90), keep the 100 listings closest
to the resume by TF-IDF, then remove senior-only, non-English and
non-technical posts. Deterministic: same input, same output.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

RECALL_CUTOFF = 100
MIN_RESUME_CHARS = 40


def read_resume(path: Path) -> str:
    """Text of a .pdf, .docx, .txt or .md resume. Raises ValueError if unreadable."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pymupdf

        with pymupdf.open(str(path)) as doc:
            text = "\n".join(t for t in (page.get_text("text") for page in doc) if t)
    elif suffix == ".docx":
        import docx

        d = docx.Document(str(path))
        parts = [p.text for p in d.paragraphs]
        parts += [c.text for t in d.tables for r in t.rows for c in r.cells if c.text]
        for sec in d.sections:
            for hf in (sec.header, sec.first_page_header, sec.footer, sec.first_page_footer):
                parts += [p.text for p in hf.paragraphs if p.text]
        text = "\n".join(p for p in parts if p)
    elif suffix in (".txt", ".md", ""):
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported file type {suffix!r}. Use PDF, DOCX or TXT.")
    text = (text or "").strip()
    if len(text) < MIN_RESUME_CHARS:
        raise ValueError("The resume has almost no readable text (scanned PDF?).")
    return text


# --- Deduplication ----------------------------------------------------------
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (text or "").lower())).strip()


def dedupe(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Exact pass on company|title|location, then TF-IDF near-duplicates (> 0.90)."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for job in jobs:
        key = "|".join(_norm(job.get(k, "")) for k in ("company", "title", "location_text"))
        groups.setdefault(key, []).append(job)
    jobs = [max(g, key=lambda j: len(j.get("description_text") or "")) for g in groups.values()]
    descs = [j.get("description_text") or "" for j in jobs]
    valid = [i for i, d in enumerate(descs) if d.strip()]
    if len(valid) <= 1:
        return jobs
    try:
        sims = cosine_similarity(
            TfidfVectorizer(stop_words="english").fit_transform([descs[i] for i in valid])
        )
    except ValueError:
        return jobs
    out = [j for i, j in enumerate(jobs) if i not in valid]
    seen = [False] * len(valid)
    for a in range(len(valid)):
        if seen[a]:
            continue
        group = [valid[a]]
        seen[a] = True
        for b in range(a + 1, len(valid)):
            if not seen[b] and sims[a, b] > 0.90:
                group.append(valid[b])
                seen[b] = True
        out.append(jobs[max(group, key=lambda i: len(descs[i]))])
    return out


# --- Filters ----------------------------------------------------------------
_YW = r"(?:years?|yrs?)\b"
_MORE = r"(?:\s*\+)?\s*(?:or\s+more\s+|plus\s+)?"
_PAREN = r"(?:\s*\(\s*(?:\d{1,2}|[a-z]+)\s*\+?\s*\))?"
_NOTEXP = r"(?!\s+(?:degree|program|programme|ago|old)\b)"
_WR = r"(?:four|five|six|seven|eight|nine|ten)"
_QUAL = r"\b(?:at\s+least|minimum(?:\s+of)?|min\.?)\s+"
_SENIOR_YEARS = re.compile(
    r"\b(?:[4-9]|[1-9][0-9])" + _PAREN + _MORE + r"\s*" + _YW + _NOTEXP + "|"
    r"(?:"
    + _QUAL
    + _WR
    + _PAREN
    + _MORE
    + r"\s*"
    + _YW
    + _NOTEXP
    + r"|\b"
    + _WR
    + _PAREN
    + _MORE
    + r"\s*"
    + _YW
    + _NOTEXP
    + r"(?=[^.]{0,40}?\bexperience\b))",
    re.IGNORECASE,
)
_I = re.IGNORECASE
_KEEP = re.compile(r"\b(?:intern|interns|internship|graduate|trainee|junior|entry|new grad)\b", _I)
_DROP = re.compile(r"\b(?:staff|principal|director|vp|head|chief|manager)\b", _I)
_SALES = re.compile(
    r"\b(?:sales|pre-?sales|account|accounts|sdr|bdr|business\s+development|"
    r"business\s+developer)\b",
    _I,
)
_TECH = re.compile(
    r"\b(?:engineers?|developers?|programmers?|scientists?|ml|machine\s+learning|"
    r"ai|devops|devsecops|sre|architects?|firmware|embedded|qa|test|tester|"
    r"testing|security|cybersecurity|"
    r"(?:data|bi|business\s+intelligence|analytics)\s+analysts?)\b",
    _I,
)
_NONTECH = re.compile(
    r"\b(?:sales|sdr|bdr|business\s+development|account\s+executives?|"
    r"account\s+managers?|executives?|recruiters?|recruiting|recruitment|"
    r"talent|hr|human\s+resources|people\s+partner|people\s+operations|"
    r"marketing|marketer|content|moderators?|copywriter|writer|"
    r"(?:product|ux|ui|graphic|visual|brand|interaction|motion|web|service)"
    r"(?:\s*/\s*(?:ux|ui))?\s+designers?|"
    r"customer\s+(?:success|support|service|care|experience)|"
    r"(?:office|executive|virtual|administrative|personal)\s+assistant|"
    r"receptionist|accountant|accounting|bookkeeper|bookkeeping|payroll|"
    r"legal|lawyer|paralegal|counsel|community\s+manager|community|"
    r"partnerships?|social\s+media|product\s+owner|product\s+specialist|"
    r"produktspezialist\w*|annotation|annotator|data\s+entry|"
    r"transcriptionist)\b",
    _I,
)
_GIG = re.compile(
    r"\b(?:annotation|annotator|annotators|data\s+entry|labell?ing|writer|"
    r"copywriter|transcriptionist|transcription)\b",
    _I,
)
_BUILDER = re.compile(r"\b(?:engineers?|developers?|programmers?|scientists?)\b", _I)
_PRESALES = re.compile(
    r"\b(?:solutions?|consulting)\s+(?:architects?|architecture|engineers?|consultants?)\b", _I
)
_PRESALES_SIG = re.compile(
    r"\b(?:pre-?sales|quota|account\s+executives?|clos(?:e|ing)\s+deals?|"
    r"prospects?|sales\s+cycles?|deal\s+cycles?|revenue\s+targets?)\b",
    _I,
)


def is_early_career(title: str, description: str) -> bool:
    if _KEEP.search(title or ""):
        return True
    if _DROP.search(title or ""):
        return False
    return not _SENIOR_YEARS.search(description or "")


def is_technical_role(title: str, description: str = "") -> bool:
    title = title or ""
    if _SALES.search(title):
        return False
    if _PRESALES.search(title):
        signals = {
            re.sub(r"[\s-]+", "", m.lower()).replace("closing", "close").rstrip("s")
            for m in _PRESALES_SIG.findall(description or "")
        }
        if len(signals) >= 2:
            return False
    if _GIG.search(title) and not _BUILDER.search(title):
        return False
    if _TECH.search(title):
        return True
    return not _NONTECH.search(title)


_EN = frozenset(
    "the and of to is are with for you your we our this that on be as have from at by or it "
    "its they their who what which can not but if all has been were was more about into than "
    "these those would should could must".split()
)
_DE = frozenset(
    "der die das und mit für wir sie ist ein eine einen einem zu den dem des von auf nicht "
    "oder bei auch im sich werden wird unsere unser unseren du dich dein deine ihre ihr bist "
    "sind haben über nach wie zum zur dass".split()
)
_FR = frozenset(
    "le la les et des du une est nous vous pour avec dans sur qui que au aux ce cette ou pas "
    "sont notre nos votre vos tu ton ta tes toi un en de été être".split()
)
_ES = frozenset(
    "el la los las y del con para por una es en que su sus nuestro nuestra nuestros como más "
    "al se lo tu tus un de te este esta estos somos eres".split()
)
_WORD = re.compile(r"[^\W\d_]+")


def is_probably_english(text: str, description: str = "") -> bool:
    sample = html.unescape(html.unescape(f"{text or ''} {(description or '')[:400]}"))
    sample = re.sub(r"<[^>]+>", " ", sample).replace("'", " ").replace("’", " ")
    tokens = [t.lower() for t in _WORD.findall(sample)]
    if not tokens:
        return True
    en = sum(t in _EN for t in tokens)
    other = max(sum(t in s for t in tokens) for s in (_DE, _FR, _ES))
    return en + other < 4 or en >= other


# --- Experience and title ---------------------------------------------------
_NUMS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
_NUM = r"(?:\d{1,2}(?:\.\d)?|" + "|".join(_NUMS) + r")"
_YEARS = re.compile(
    r"(?<![\w.,$/€£-])(?P<lo>" + _NUM + r")(?:\s*(?:-|–|to)\s*(?P<hi>" + _NUM + r"))?"
    r"\s*\+?\s*(?:years?|yrs?)\b(?!\s+(?:ago|old)\b)(?!\s+of\s+age\b)",
    re.IGNORECASE,
)
_PERIOD = re.compile(r"\b(?:past|last|next|first|within|every|in)\s+(?:the\s+)?$", re.IGNORECASE)
_ROLE = re.compile(
    r"\b(?:engineer|developer|analyst|scientist|designer|intern|architect|programmer|"
    r"consultant|administrator|specialist|researcher|technician|manager|lead|devops|sre|"
    r"tester|trainee|graduate|associate|coder)s?\b",
    re.IGNORECASE,
)


def _years(text: str) -> list[float]:
    vals = []
    for m in _YEARS.finditer(text or ""):
        if _PERIOD.search(text[max(0, m.start() - 20) : m.start()]):
            continue
        tok = m.group("lo").strip().lower()
        lo = float(_NUMS[tok]) if tok in _NUMS else float(tok)
        if 0 < lo <= 40.0:
            vals.append(lo)
    return vals


def resume_title(text: str) -> str:
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    for line in lines[:5]:
        c = re.sub(r"^(?:title|role|position)\s*:\s*", "", line, flags=re.IGNORECASE)
        c = c.strip(" \t-|:;,.")
        if not c or "@" in c or "http" in c.lower() or len(c) > 60 or len(c.split()) > 8:
            continue
        if _ROLE.search(c):
            return c
    return ""


# --- Screening --------------------------------------------------------------
def recall(resume: str, jobs: list[dict[str, Any]], cutoff: int) -> list[dict[str, Any]]:
    """Keep the `cutoff` jobs whose descriptions are closest to the resume (TF-IDF)."""
    corpus = [j.get("description_text") or "" for j in jobs]
    try:
        vec = TfidfVectorizer(stop_words="english")
        matrix = vec.fit_transform(corpus)
        sims = cosine_similarity(vec.transform([resume]), matrix)[0]
    except ValueError:
        sims = np.zeros(len(jobs))
    return [jobs[i] for i in np.argsort(sims, kind="stable")[::-1][:cutoff]]


def screen(resume: str, jobs: list[dict[str, Any]], do_dedupe: bool = True) -> dict[str, Any]:
    pool = dedupe(jobs) if do_dedupe else list(jobs)
    kept = [
        j
        for j in recall(resume, pool, RECALL_CUTOFF)
        if (j.get("description_text") or "").strip()
        and is_early_career(j.get("title", ""), j.get("description_text", ""))
        and is_probably_english(j.get("title", ""), j.get("description_text", ""))
        and is_technical_role(j.get("title", ""), j.get("description_text", ""))
    ]
    kept = [{**j, "required_years": min(_years(j["description_text"]), default=None)} for j in kept]
    return {
        "scanned": len(pool),
        "passed_screening": len(kept),
        "resume_years": max(_years(resume), default=None),
        "resume_title": resume_title(resume),
        "jobs": kept,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--resume", required=True, type=Path, help="PDF, DOCX or TXT resume")
    parser.add_argument("--jobs", default="jobs.json", type=Path, help="output of fetch_jobs.py")
    parser.add_argument("--out", default="screened.json", type=Path, help="output file")
    args = parser.parse_args(argv)
    try:
        resume = read_resume(args.resume)
        raw = json.loads(args.jobs.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    feed = raw if isinstance(raw, dict) else {"source": "file", "jobs": raw}
    jobs = [j for j in feed.get("jobs") or [] if isinstance(j, dict)]
    if not jobs:
        print("error: no listings in the jobs file; run fetch_jobs.py again", file=sys.stderr)
        return 3
    result = screen(resume, jobs)
    result["resume_text"] = resume
    result["feed"] = {k: feed.get(k) for k in ("source", "fetched_at", "per_source", "warning")}
    args.out.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(
        f"Screened {result['scanned']} listings: {result['passed_screening']} passed.",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
