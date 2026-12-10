"""Resume and job text signals: years of experience and the headline role.

Moved out of jobfeed.funnel to keep each module small; jobfeed.funnel
re-exports every name here, so existing imports keep working.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------
_NUMBER_WORDS: dict[str, float] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
_NUM = r"(?:\d{1,2}(?:\.\d)?|" + "|".join(_NUMBER_WORDS) + r")"

# A year count is a number (optionally a range) immediately followed by an
# optional "+" and the word year/years/yr/yrs. Rules that keep false positives
# out:
#   - the number must not be glued to a digit, '.', ',', '$', '/', or letters
#     on its left, so "$120,000 a year", "24/7", "Python 3", "2024" never match;
#   - the year word must follow the number with only spaces between them, so
#     "4-year degree" (a hyphenated adjective) and "per year" do not match;
#   - "N years ago", "N years old", "N years of age" are not experience;
#   - a mention preceded by "past", "last", "next", "first", "within",
#     "every" or "in" is a time period, not a requirement ("in the past 5 years");
#   - values above 40 are ignored.
_YEARS_RE = re.compile(
    r"(?<![\w.,$/€£-])"
    r"(?P<lo>" + _NUM + r")"
    r"(?:\s*(?:-|–|to)\s*(?P<hi>" + _NUM + r"))?"
    r"\s*\+?\s*(?:years?|yrs?)\b"
    r"(?!\s+(?:ago|old)\b)(?!\s+of\s+age\b)",
    re.IGNORECASE,
)
_PERIOD_BEFORE_RE = re.compile(
    r"\b(?:past|last|next|first|within|every|in)\s+(?:the\s+)?$", re.IGNORECASE
)
_MAX_PLAUSIBLE_YEARS = 40.0


def _to_number(token: str) -> float:
    token = token.strip().lower()
    if token in _NUMBER_WORDS:
        return float(_NUMBER_WORDS[token])
    return float(token)


def _year_mentions(text: str) -> list[float]:
    """Return every explicit year count found in text, in order.

    A range ("3-5 years", "2 to 4 yrs") contributes its lower bound.
    """
    if not text:
        return []
    values: list[float] = []
    for m in _YEARS_RE.finditer(text):
        before = text[max(0, m.start() - 20) : m.start()]
        if _PERIOD_BEFORE_RE.search(before):
            continue
        lo = _to_number(m.group("lo"))
        if 0 < lo <= _MAX_PLAUSIBLE_YEARS:
            values.append(lo)
    return values


def extract_years(text: str, mode: str = "max") -> float | None:
    """Find explicit year counts in text ("4 years", "3+ years", "3-5 yrs").

    Args:
        text: Resume or job description text.
        mode: "max" for a resume (the largest number of years mentioned) or
            "min" for a job (the smallest requirement found, so "3-5 years"
            gives 3). Default "max". Use extract_resume_years /
            extract_required_years when the intent should be explicit.

    Returns:
        Years as a float, or None when no year count is present.
    """
    if mode not in ("max", "min"):
        raise ValueError("mode must be 'max' or 'min'")
    values = _year_mentions(text)
    if not values:
        return None
    return max(values) if mode == "max" else min(values)


def extract_resume_years(resume_text: str) -> float | None:
    """Largest year count mentioned in a resume, or None if there is none."""
    return extract_years(resume_text, mode="max")


def extract_required_years(job_text: str) -> float | None:
    """Smallest year requirement mentioned in a job, or None if there is none."""
    return extract_years(job_text, mode="min")


def experience_alignment(resume_years: float | None, required_years: float | None) -> float:
    """Score how well the candidate's years meet the job's requirement.

    Rules:
        job states no requirement         -> 1.0
        resume_years >= required          -> 1.0
        required - resume_years <= 1      -> 0.5
        otherwise                         -> 0.0

    A resume with no year count (None) is treated as 0 years, i.e. a fresh
    graduate.
    """
    if required_years is None:
        return 1.0
    have = float(resume_years) if resume_years is not None else 0.0
    need = float(required_years)
    if have >= need:
        return 1.0
    if need - have <= 1.0:
        return 0.5
    return 0.0


# ---------------------------------------------------------------------------
# Title
# ---------------------------------------------------------------------------
_ROLE_WORDS = (
    "engineer",
    "developer",
    "analyst",
    "scientist",
    "designer",
    "intern",
    "architect",
    "programmer",
    "consultant",
    "administrator",
    "specialist",
    "researcher",
    "technician",
    "manager",
    "lead",
    "devops",
    "sre",
    "tester",
    "trainee",
    "graduate",
    "associate",
    "coder",
)
_ROLE_RE = re.compile(r"\b(?:" + "|".join(_ROLE_WORDS) + r")s?\b", re.IGNORECASE)
_TITLE_SCAN_LINES = 5
_TITLE_MAX_WORDS = 8
_TITLE_MAX_CHARS = 60


def extract_resume_title(resume_text: str) -> str:
    """Return the candidate's headline role from the top of a resume.

    Looks at the first 5 non-empty lines and returns the first short line
    (at most 8 words and 60 characters) that contains a role word such as
    engineer, developer, analyst, scientist, designer or intern. Lines that
    hold an email address or a URL are skipped. Returns "" when no such line
    exists.
    """
    if not resume_text:
        return ""
    lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]
    for line in lines[:_TITLE_SCAN_LINES]:
        candidate = re.sub(r"^(?:title|role|position)\s*:\s*", "", line, flags=re.IGNORECASE)
        candidate = candidate.strip(" \t-|:;,.")
        if not candidate or "@" in candidate or "http" in candidate.lower():
            continue
        if len(candidate) > _TITLE_MAX_CHARS or len(candidate.split()) > _TITLE_MAX_WORDS:
            continue
        if _ROLE_RE.search(candidate):
            return candidate
    return ""
