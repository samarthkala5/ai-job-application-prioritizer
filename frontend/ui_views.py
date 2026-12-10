"""Shortlist view model and the HTML for job rows and the 'Why this job?' panel."""

from __future__ import annotations

import csv
import io

from ui_common import (
    TIER_FALLBACK_LABELS,
    _esc,
    _fmt,
    _num,
    _safe_url,
    _source_name,
    learn_url,
)


def _fallback_tier(skill_overlap: float, experience: float | None) -> int:
    """Used only if the funnel output has no tier yet."""
    try:
        from jobfeed.funnel import classify_tier

        tier = int(classify_tier(skill_overlap, 1.0 if experience is None else experience))
        if tier in (1, 2, 3):
            return tier
    except Exception:
        pass
    exp = 1.0 if experience is None else experience
    if skill_overlap > 0.70 and exp > 0.5:
        return 1
    if skill_overlap < 0.40:
        return 3
    return 2


def to_view(job: dict) -> dict:
    """Normalise one funnel result into what the UI needs, with safe defaults."""
    overlap = _num(job.get("skill_overlap"), None)
    if overlap is None:
        overlap = _num(job.get("coverage"), 0.0) or 0.0
    experience = _num(job.get("experience_alignment"), None)
    tier = job.get("tier")
    try:
        tier = int(tier)
    except (TypeError, ValueError):
        tier = None
    if tier not in (1, 2, 3):
        tier = _fallback_tier(overlap, experience)
    matched = [str(s) for s in (job.get("matched_skills") or [])]
    missing = [str(s) for s in (job.get("missing_skills") or [])]
    missing_count = job.get("missing_count")
    if not isinstance(missing_count, int):
        missing_count = len(missing)
    score = _num(job.get("hybrid_score"), None)
    if score is None:
        score = _num(job.get("priority_score"), 0.0)
    effort = job.get("effort_chance")
    return {
        "id": str(job.get("id") or ""),
        "title": str(job.get("title") or "Untitled role"),
        "company": str(job.get("company") or "Company not listed"),
        "url": _safe_url(job.get("url")),
        "source": str(job.get("source") or ""),
        "tier": tier,
        "tier_label": str(job.get("tier_label") or TIER_FALLBACK_LABELS[tier]),
        "skill_overlap": overlap,
        "semantic": _num(job.get("semantic_score"), None),
        "experience": experience,
        "title_match": _num(job.get("title_match"), None),
        "score": score,
        "resume_years": _num(job.get("resume_years"), None),
        "required_years": _num(job.get("required_years"), None),
        "matched": matched,
        "missing": missing,
        "missing_count": missing_count,
        "effort_chance": effort if isinstance(effort, list) else None,
    }


def build_views(results: list[dict]) -> list[dict]:
    """Tier 1 first, and within a tier keep the funnel's own order."""
    views = [to_view(r) for r in results if isinstance(r, dict)]
    order = sorted(range(len(views)), key=lambda i: (views[i]["tier"], i))
    return [views[i] for i in order]


def build_csv(views: list[dict]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "rank",
            "job_title",
            "company",
            "tier",
            "tier_label",
            "skill_match_pct",
            "missing_skills_count",
            "matched_skills",
            "missing_skills",
            "priority_score",
            "skill_overlap",
            "semantic",
            "experience",
            "title_match",
            "url",
            "source",
        ]
    )
    for i, v in enumerate(views, 1):
        writer.writerow(
            [
                i,
                v["title"],
                v["company"],
                v["tier"],
                v["tier_label"],
                round(v["skill_overlap"] * 100),
                v["missing_count"],
                "; ".join(v["matched"]),
                "; ".join(v["missing"]),
                _fmt(v["score"], 4),
                _fmt(v["skill_overlap"], 4),
                _fmt(v["semantic"], 4),
                _fmt(v["experience"], 4),
                _fmt(v["title_match"], 4),
                v["url"],
                v["source"],
            ]
        )
    return out.getvalue().encode("utf-8")


def _tier_badge(tier: int, label: str) -> str:
    return f'<span class="jp-tier t{tier}" title="{_esc(label)}">Tier {tier}</span>'


def _tags(skills: list[str], kind: str, empty: str) -> str:
    if not skills:
        return f"<p>{_esc(empty)}</p>"
    if kind == "miss":
        chips = "".join(
            f'<a class="jp-tag miss jp-learn" href="{_esc(learn_url(s))}" target="_blank" '
            f'rel="noopener noreferrer" title="Find a fast way to learn {_esc(s)}">'
            f"{_esc(s)} &#8599;</a>"
            for s in skills
        )
        hint = '<p class="jp-est">Tap a missing skill to find a fast way to learn it.</p>'
        return f'<div class="jp-tags">{chips}</div>{hint}'
    chips = "".join(f'<span class="jp-tag {kind}">{_esc(s)}</span>' for s in skills)
    return f'<div class="jp-tags">{chips}</div>'


def _verdict_class(verdict: str) -> str:
    v = verdict.lower()
    if "quick" in v:
        return "quick"
    if "worth" in v:
        return "worth"
    if "skip" in v or "nice" in v:
        return "skip"
    return ""


def _effort_table(view: dict) -> str:
    if not view["missing"] and not view["effort_chance"]:
        return "<p>Nothing missing for this one.</p>"
    rows = view["effort_chance"]
    if not rows:
        return "<p>Effort estimate unavailable.</p>"
    body = []
    rough = False
    for row in rows:
        if not isinstance(row, dict):
            continue
        weeks = row.get("effort_weeks")
        try:
            weeks_txt = f"{int(weeks)} wk"
        except (TypeError, ValueError):
            weeks_txt = "n/a"
        mark = ""
        if row.get("estimated"):
            rough = True
            mark = ' <span class="jp-est">rough</span>'
        verdict = str(row.get("verdict") or "")
        body.append(
            f"<tr><td>{_esc(row.get('skill', ''))}</td>"
            f"<td>{_esc(weeks_txt)}{mark}</td>"
            f"<td>{_esc(row.get('demand') or 'n/a')}</td>"
            f'<td class="jp-verdict {_verdict_class(verdict)}">{_esc(verdict or "n/a")}</td></tr>'
        )
    if not body:
        return "<p>Effort estimate unavailable.</p>"
    note = "Effort and demand are hand-set estimates for a student, not measured data."
    if rough:
        note += ' "Rough" means the skill is not in the table, so it gets a default of 4 weeks.'
    note = f'<p class="jp-est" style="margin-top:0.45rem">{_esc(note)}</p>'
    return (
        '<table class="jp-mini"><thead><tr><th>Skill</th><th>Effort</th>'
        "<th>Demand</th><th>Verdict</th></tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table>{note}"
    )


def _experience_line(view: dict) -> str:
    have, need = view["resume_years"], view["required_years"]
    if have is None and need is None:
        return ""
    parts = []
    if have is not None:
        parts.append(f"Your resume shows about {have:g} years.")
    if need is not None:
        parts.append(f"The listing asks for {need:g}+.")
    return f'<p style="margin-top:0.9rem">{_esc(" ".join(parts))}</p>'


def _why_panel(view: dict) -> str:
    scores = (
        f"<span>Skill overlap, weight 0.40</span><span>{_fmt(view['skill_overlap'])}</span>"
        f"<span>Semantic similarity, weight 0.30</span><span>{_fmt(view['semantic'])}</span>"
        f"<span>Experience fit, weight 0.20</span><span>{_fmt(view['experience'])}</span>"
        f"<span>Title match, weight 0.10</span><span>{_fmt(view['title_match'])}</span>"
        f'<span class="total">Priority score</span><span class="total">{_fmt(view["score"])}</span>'
    )
    apply = ""
    if view["url"]:
        apply = (
            f'<a class="jp-apply" href="{_esc(view["url"])}" target="_blank" '
            f'rel="noopener noreferrer">Open the listing on '
            f"{_esc(_source_name(view['source']))}</a>"
        )
    left = (
        f"<p>{_esc(view['tier_label'])}. You have {len(view['matched'])} of "
        f"{len(view['matched']) + view['missing_count']} skills this listing names.</p>"
        "<h4>Matched skills</h4>"
        f"{_tags(view['matched'], 'have', 'None of the listed skills matched.')}"
        "<h4>Missing skills</h4>"
        f"{_tags(view['missing'], 'miss', 'None. You cover every skill it names.')}"
        f"<h4>Effort vs. chance</h4>{_effort_table(view)}"
    )
    right = (
        f'<h4>Score breakdown</h4><div class="jp-scores">{scores}</div>'
        f"{_experience_line(view)}{apply}"
    )
    return f'<div class="jp-why"><div>{left}</div><div>{right}</div></div>'


def shortlist_html(views: list[dict]) -> str:
    head = (
        '<div class="jp-grid jp-head">'
        '<span class="num">#</span><span>Job title</span><span class="c-company">Company</span>'
        '<span><span class="lg">Priority tier</span><span class="sm">Tier</span></span><span '
        'class="num c-match">Skill match</span>'
        '<span class="num c-missing">Missing</span><span></span></div>'
    )
    items = []
    for i, v in enumerate(views, 1):
        pick = '<span class="jp-pick">Apply here first</span>' if i == 1 else ""
        row = (
            '<summary class="jp-grid jp-row" title="Why this job?">'
            f'<span class="num jp-rank">{i:02d}</span>'
            f'<span class="jp-title">{pick}{_esc(v["title"])}'
            f'<span class="jp-sub">{_esc(v["company"])}</span></span>'
            f'<span class="jp-company c-company">{_esc(v["company"])}</span>'
            f"<span>{_tier_badge(v['tier'], v['tier_label'])}</span>"
            f'<span class="num c-match">{round(v["skill_overlap"] * 100)}%</span>'
            f'<span class="num c-missing">{v["missing_count"]}</span>'
            '<span class="jp-chev" aria-hidden="true">&#8250;</span>'
            "</summary>"
        )
        cls = "jp-item top" if i == 1 else "jp-item"
        items.append(f'<details class="{cls}">{row}{_why_panel(v)}</details>')
    return f'<div class="jp-list">{head}{"".join(items)}</div>'


def _job_rows_html(
    jobs: list[dict], show_fit: bool = False, empty: str = "No listings to show."
) -> str:
    if not jobs:
        return f'<p class="jp-note">{_esc(empty)}</p>'
    rows = []
    for j in jobs:
        meta = " · ".join(
            x
            for x in [
                str(j.get("company") or ""),
                str(j.get("location_text") or j.get("location") or ""),
                str(j.get("employment_type") or ""),
            ]
            if x.strip()
        )
        fit = ""
        if show_fit and j.get("fit"):
            cls = {"Strong match": "s", "Possible match": "p"}.get(j["fit"], "x")
            pct = round(float(j.get("score") or 0) * 100)
            fit = f'<span class="jp-fit {cls}">{_esc(j["fit"])} · {pct}</span>'
        url = _safe_url(j.get("url"))
        link = (
            f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">Open listing</a>'
            if url
            else ""
        )
        rows.append(
            f'<div class="jp-jobrow"><div><p '
            f'class="t">{_esc(j.get("title") or "Untitled role")}</p>'
            f'<p class="m">{_esc(meta)}</p></div><div class="r">{fit}{link}</div></div>'
        )
    return f'<div class="jp-jobrows">{"".join(rows)}</div>'
