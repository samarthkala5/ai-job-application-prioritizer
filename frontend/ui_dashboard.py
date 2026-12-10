"""The step-4 dashboard: KPIs, pipeline, tier bar, skill payoff and plan."""

from __future__ import annotations

import streamlit as st
from ui_common import (
    TIER_SHORT,
    _anchor,
    _esc,
    _go,
    _num,
    _restart,
    _safe_url,
    agent_skill_url,
    learn_url,
)
from ui_tracker import (
    add_to_tracker,
)
from ui_views import (
    _job_rows_html,
    build_csv,
    shortlist_html,
)


def pipeline_html(stats: dict, pool: int, shortlisted: int) -> str:
    """181 scanned -> 46 passed screening -> 12 shortlisted, from run_funnel's stats."""
    raw = int(_num(stats.get("raw_count"), pool) or 0)
    screened = _num(stats.get("stage4_count"), None)
    final = int(_num(stats.get("final_count"), shortlisted) or 0)
    steps = [(raw, "scanned", "")]
    if screened is not None:
        steps.append((int(screened), "passed screening", ""))
    steps.append((final, "shortlisted", " last"))
    parts = []
    for i, (n, label, extra) in enumerate(steps):
        if i:
            parts.append('<span class="arrow" aria-hidden="true">&rarr;</span>')
        parts.append(
            f'<span class="step{extra}"><span class="n">{n}</span><span '
            f'class="l">{label}</span></span>'
        )
    return f'<div class="jp-pipe" aria-label="Ranking pipeline">{"".join(parts)}</div>'


def tier_bar_html(views: list[dict]) -> str:
    """One flat stacked bar of Tier 1/2/3 counts, plus a legend."""
    counts = {t: sum(1 for v in views if v["tier"] == t) for t in (1, 2, 3)}
    total = sum(counts.values()) or 1
    segs = "".join(
        f'<span class="t{t}" style="flex:{counts[t]} 1 0" title="Tier {t}: {counts[t]}"></span>'
        for t in (1, 2, 3)
        if counts[t]
    )
    legend = "".join(
        f'<span class="item"><span class="sw t{t}"></span>Tier {t}, {TIER_SHORT[t].lower()} '
        f"<b>{counts[t]}</b></span>"
        for t in (1, 2, 3)
    )
    label = ", ".join(f"Tier {t}: {counts[t]} of {total}" for t in (1, 2, 3))
    return (
        f'<div class="jp-tierbar"><div class="jp-bar" role="img" aria-label="{label}">{segs}</div>'
        f'<div class="jp-legend">{legend}</div></div>'
    )


def kpis_html(data: dict) -> str:
    views = data.get("views") or []
    payoff = data.get("payoff") or []
    saved = data.get("saved") or {}
    t1 = sum(1 for v in views if v["tier"] == 1)
    best = payoff[0] if payoff else None
    best_txt = _esc(best["skill"]) if best else "None needed"
    best_sub = (
        f"moves {best['upgrades']} job{'s' if best['upgrades'] != 1 else ''} up a tier"
        if best and best["upgrades"]
        else (f"missing in {best['jobs']} of your jobs" if best else "no gaps in your shortlist")
    )
    shown = len(views) + len(data.get("other") or [])
    cards = [
        ("Ranked for you", str(shown), f"from {data.get('pool', 0)} live listings"),
        ("Apply now", str(t1), "Tier 1 jobs, top priority"),
        (
            "Reading time saved",
            f"{saved.get('hours', 0):g} h",
            f"at an assumed {saved.get('minutes_per_posting', 4)} min per posting",
        ),
        ("Best skill to learn", best_txt, best_sub),
    ]
    return (
        '<div class="jp-kpis">'
        + "".join(
            f'<div class="jp-kpi"><span class="l">{label}</span><b>{v}</b><span '
            f'class="s">{_esc(s)}</span></div>'
            for label, v, s in cards
        )
        + "</div>"
    )


def payoff_html(payoff: list[dict]) -> str:
    if not payoff:
        return (
            '<p class="jp-note">Your shortlist has no missing skills. Nothing to learn first.</p>'
        )
    top = max(max(r["jobs"] for r in payoff), 1)
    rows = []
    for r in payoff:
        weeks = f"{int(r['effort_weeks'])} wk" if r.get("effort_weeks") else "n/a"
        rough = " (rough)" if r.get("estimated") else ""
        up = f'<span class="up">+{r["upgrades"]} tier up</span>' if r["upgrades"] else ""
        rows.append(
            f'<div class="jp-pay"><div class="h"><a class="sk jp-learn" '
            f'href="{_esc(learn_url(r["skill"]))}" target="_blank" rel="noopener noreferrer" '
            f'title="Find a fast way to learn {_esc(r["skill"])}">'
            f"{_esc(r['skill'])} &#8599;</a>{up}"
            f'<span class="mt">{_esc(weeks + rough)} · {_esc(r.get("verdict") or "")}</span></div>'
            f'<div class="bar"><span style="width:{round(r["jobs"] / top * 100)}%"></span></div>'
            f'<span class="ft">asked for in {r["jobs"]} of your shortlisted jobs</span></div>'
        )
    return (
        '<div class="jp-pays">' + "".join(rows) + "</div>"
        '<p class="jp-est">Weeks and demand are our team\'s estimates, not measured data.</p>'
    )


def plan_html(data: dict) -> str:
    views = data.get("views") or []
    other = data.get("other") or []
    payoff = data.get("payoff") or []
    t1 = [v for v in views if v["tier"] == 1]
    steps = []
    if t1:
        steps.append(
            f"Apply to your {len(t1)} Tier 1 job{'s' if len(t1) != 1 else ''} first, starting with "
            f"<b>{_esc(t1[0]['title'])}</b>."
        )
    elif views:
        steps.append(
            f"No Tier 1 job yet. Start with <b>{_esc(views[0]['title'])}</b>, the strongest match."
        )
    elif other:
        steps.append(
            f"Start with <b>{_esc(other[0]['title'])}</b>, the closest match in your lanes."
        )
    best = next((r for r in payoff if r["upgrades"]), payoff[0] if payoff else None)
    if best:
        weeks = (
            f"about {int(best['effort_weeks'])} weeks"
            if best.get("effort_weeks")
            else "a few weeks"
        )
        gain = (
            f"moves {best['upgrades']} job{'s' if best['upgrades'] != 1 else ''} up a tier"
            if best["upgrades"]
            else f"is asked for in {best['jobs']} of your jobs"
        )
        steps.append(f"Learn <b>{_esc(best['skill'])}</b> ({weeks}). It {gain}.")
    steps.append(
        "Save every job you apply to in the tracker below, with a follow-up date a week out."
    )
    items = "".join(f"<li>{s}</li>" for s in steps)
    return f'<ol class="jp-plan">{items}</ol>'


def agent_skill_html(url: str) -> str:
    """Panel pointing from the free app to the agent skill (weekly runs, tailoring)."""
    return (
        '<div class="jp-skill">'
        '<p class="jp-skill-kicker">For Claude Code, Codex, Cursor and other agents</p>'
        '<p class="jp-skill-title">Want this every week, without uploading again?</p>'
        '<ul class="jp-skill-list">'
        "<li>Each run shows only the new matches and the jobs that moved up a tier.</li>"
        "<li>Drafts resume bullets for every Tier 1 job, using only lines already in your "
        "resume.</li>"
        "<li>Tracks your applications and tells you when a follow-up is due.</li>"
        "<li>Runs on your own computer. Your resume never leaves it.</li>"
        "</ul>"
        f'<a class="jp-skill-btn" href="{_esc(_safe_url(url))}" target="_blank" '
        'rel="noopener noreferrer">Get the agent skill</a>'
        "</div>"
    )


def render_dashboard(data: dict) -> None:
    views: list[dict] = data.get("views") or []
    other: list[dict] = data.get("other") or []
    stats: dict = data.get("stats") or {}
    _anchor("dashboard")
    left, right = st.columns([8, 4], vertical_alignment="bottom", gap="large")
    with left:
        lanes = ", ".join(data.get("lanes") or []) or "your lanes"
        st.markdown(
            '<h2 class="jp-h2">Your Shortlist</h2>'
            f'<p class="jp-summary">Ranked for {_esc(data.get("origin", "your resume"))} in '
            f"{_esc(lanes)}.</p>",
            unsafe_allow_html=True,
        )
    with right:
        if views:
            st.download_button(
                "Download shortlist (CSV)",
                data=build_csv(views),
                file_name="job_shortlist.csv",
                mime="text/csv",
                key="download_csv",
                width="stretch",
            )
    st.markdown(kpis_html(data), unsafe_allow_html=True)

    if data.get("tech_pool"):
        st.markdown(
            pipeline_html(
                {**stats, "final_count": len(views)}, data.get("tech_pool", 0), len(views)
            ),
            unsafe_allow_html=True,
        )
    if views:
        st.markdown(tier_bar_html(views), unsafe_allow_html=True)

    c1, c2 = st.columns([7, 5], gap="large")
    with c1:
        st.markdown(
            '<p class="jp-h3 in">Skills with the biggest payoff</p>', unsafe_allow_html=True
        )
        st.markdown(payoff_html(data.get("payoff") or []), unsafe_allow_html=True)
    with c2:
        st.markdown('<p class="jp-h3 in">Your plan this week</p>', unsafe_allow_html=True)
        st.markdown(plan_html(data), unsafe_allow_html=True)

    st.markdown(
        '<p class="jp-h3 in" style="margin-top:1.8rem">Technical jobs, ranked and tiered</p>',
        unsafe_allow_html=True,
    )
    if views:
        hidden = int(data.get("hidden_zero") or 0)
        extra = (
            f" We hid {hidden} job{'s' if hidden != 1 else ''} where you have none of the skills "
            f"it names."
            if hidden
            else ""
        )
        st.markdown(
            f'<p class="jp-note">Click a row to see why it made the list.{extra}</p>',
            unsafe_allow_html=True,
        )
        st.markdown(shortlist_html(views), unsafe_allow_html=True)
    elif data.get("tech_pool"):
        st.info(
            "None of the technical listings in your lanes were a clear match. A skills section "
            "that "
            "names specific tools (Python, React, SQL and so on) gives the matcher more to work "
            "with."
        )
    else:
        st.markdown(
            '<p class="jp-note">You did not pick a technical lane, so there are no tiers this '
            "time.</p>",
            unsafe_allow_html=True,
        )

    if other:
        st.markdown(
            '<p class="jp-h3 in" style="margin-top:1.8rem">Your other lanes, ranked by meaning</p>'
            '<p class="jp-note">No tiers here: our skill list covers technical roles, so these are '
            "sorted by how closely the listing reads like your resume.</p>"
            + _job_rows_html(other, show_fit=True),
            unsafe_allow_html=True,
        )

    skill_url = agent_skill_url()
    if skill_url and views:
        st.markdown(agent_skill_html(skill_url), unsafe_allow_html=True)

    # Save to tracker
    pool = [
        {
            "title": v["title"],
            "company": v["company"],
            "url": v["url"],
            "lane": f"{v.get('lane', '')} · Tier {v['tier']}",
        }
        for v in views
    ]
    pool += [
        {
            "title": o["title"],
            "company": o["company"],
            "url": o["url"],
            "lane": f"{o.get('lane', '')} · {o.get('fit', '')}",
        }
        for o in other
    ]
    if pool:
        st.markdown(
            '<p class="jp-h3 in" style="margin-top:1.8rem">Save jobs to your tracker</p>',
            unsafe_allow_html=True,
        )
        labels = [f"{p['title']} · {p['company']}" for p in pool]
        c1, c2, c3 = st.columns([6, 2, 2], vertical_alignment="bottom")
        with c1:
            chosen = st.multiselect(
                "Pick jobs to track",
                labels,
                key="track_pick",
                placeholder="Choose one or more jobs",
            )
        with c2:
            if st.button("Add to tracker", key="track_add", width="stretch", disabled=not chosen):
                n = add_to_tracker([pool[labels.index(c)] for c in chosen])
                st.toast(f"Added {n} job{'s' if n != 1 else ''} to your tracker.")
        with c3:
            t1 = [p for p, v in zip(pool, views, strict=False) if v["tier"] == 1]
            if st.button("Track all Tier 1", key="track_t1", width="stretch", disabled=not t1):
                n = add_to_tracker(t1)
                st.toast(f"Added {n} Tier 1 job{'s' if n != 1 else ''} to your tracker.")

    b1, b2, _ = st.columns([2, 2, 5])
    with b1:
        st.button("Change lanes", key="wz_back4", on_click=_go, args=(2,), width="stretch")
    with b2:
        st.button("New resume", key="wz_restart4", on_click=_restart, width="stretch")
