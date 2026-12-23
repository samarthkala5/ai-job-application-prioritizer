"""The four-step resume wizard and the ranking run behind it."""

from __future__ import annotations

import streamlit as st
from samples import SAMPLE_RESUMES
from ui_common import (
    JOB_TYPES,
    MIN_RESUME_CHARS,
    REGIONS,
    STEP_NAMES,
    _anchor,
    _esc,
    _go,
    _restart,
    log,
)
from ui_dashboard import (
    render_dashboard,
)
from ui_feed import (
    _feed_key,
    _jobs_in_lanes,
    _read_upload,
    _use_sample,
    apply_preferences,
    categorized_feed,
    ontology_skills,
    rank_meaning_cached,
    rank_subset,
    read_profile,
)
from ui_history import remember_run
from ui_views import (
    build_views,
)


def _resume_from_inputs() -> tuple[str, str] | None:
    """Return (text, origin) from the upload or paste box, or None after a warning."""
    uploaded = st.session_state.get("resume_file")
    if uploaded is not None:
        text, error = _read_upload(uploaded)
        if error:
            st.warning(error)
            return None
        origin = uploaded.name or "your file"
    else:
        text = st.session_state.get("resume_text") or ""
        origin = st.session_state.get("resume_origin") or "your pasted resume"
        if text.strip() and not any(text.strip() == s.strip() for s in SAMPLE_RESUMES.values()):
            origin = "your pasted resume"
    if not text.strip():
        st.warning("Add your resume first. Upload a PDF or DOCX, or paste the text.")
        return None
    if len(text.strip()) < MIN_RESUME_CHARS:
        st.warning(
            "That is too short to rank against. Paste the full resume, skills section included."
        )
        return None
    return text.strip(), origin


def start_wizard(feed: dict) -> None:
    st.session_state.pop("shortlist", None)
    got = _resume_from_inputs()
    if got is None:
        st.session_state.pop("step", None)
        return
    text, origin = got
    profile = read_profile(text)
    st.session_state.update(
        {
            "resume_raw": text,
            "resume_final": text,
            "origin": origin,
            "profile": profile,
            "step": 1,
            "w_title": profile["title"],
            "w_add_skills": [],
            "w_lanes": profile["lanes"] or ["software"],
            "w_type": JOB_TYPES[0],
            "w_region": REGIONS[0],
            "scroll_wizard": True,
        }
    )


def _scroll_to_wizard() -> None:
    """Bring the wizard into view after a step change (no-op if scripts are blocked)."""
    import streamlit.components.v1 as components

    components.html(
        "<script>const el = window.parent.document.getElementById('wizard');"
        "if (el) { el.scrollIntoView({behavior: 'smooth', block: 'start'}); }</script>",
        height=0,
    )


def stepper_html(current: int) -> str:
    items = []
    for i, name in enumerate(STEP_NAMES, 1):
        state = "done" if i < current else ("now" if i == current else "")
        aria = ' aria-current="step"' if i == current else ""
        items.append(
            f'<li class="{state}"{aria}><span class="dot">{i}</span><span '
            f'class="nm">{name}</span></li>'
        )
    return f'<ol class="jp-stepper" aria-label="Progress">{"".join(items)}</ol>'


def _final_resume() -> str:
    """The resume plus the user's confirmations, as the ranker will read it."""
    text = st.session_state.get("resume_raw") or ""
    title = (st.session_state.get("w_title") or "").strip()
    extra = st.session_state.get("w_add_skills") or []
    profile = st.session_state.get("profile") or {}
    if title and title != (profile.get("title") or ""):
        text = f"{title}\n{text}"
    if extra:
        text = f"{text}\nAdditional skills: {', '.join(extra)}"
    return text


def render_step_profile() -> None:
    profile = st.session_state.get("profile") or {}
    skills = profile.get("skills") or []
    years = profile.get("years")
    exp_txt = f"about {years:g} years" if years is not None else "Not stated"
    chips = (
        "".join(f'<span class="jp-tag have">{_esc(s)}</span>' for s in skills)
        or '<p class="jp-note">We did not find any skills from our list. Add them below.</p>'
    )
    st.markdown(
        '<h3 class="jp-wz-t">Is this you?</h3>'
        '<p class="jp-wz-d">This is what the ranker will read. Fix anything that looks wrong.</p>'
        '<div class="jp-facts">'
        f'<div><span class="l">Role we '
        f"detected</span><b>{_esc(profile.get('title') or 'Not found')}</b></div>"
        f'<div><span class="l">Experience</span><b>{_esc(exp_txt)}</b></div>'
        f'<div><span class="l">Skills found</span><b>{len(skills)}</b></div></div>'
        f'<p class="jp-h3 in" style="margin-top:1.2rem">Skills we found</p><div '
        f'class="jp-tags">{chips}</div>',
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.text_input(
            "Target role",
            key="w_title",
            placeholder="For example: Junior Data Analyst",
            help="Used for the title match. Leave it as detected if it is right.",
        )
    with c2:
        options = [s for s in ontology_skills() if s not in set(skills)]
        st.multiselect(
            "Add skills we missed",
            options=options,
            key="w_add_skills",
            placeholder="Search our list of 100 skills",
        )
    b1, b2, _ = st.columns([2, 2, 5])
    with b1:
        st.button(
            "Looks right, next",
            type="primary",
            key="wz_next1",
            on_click=_go,
            args=(2,),
            width="stretch",
        )
    with b2:
        st.button("Start over", key="wz_restart", on_click=_restart, width="stretch")


def render_step_lanes(feed: dict) -> None:
    from jobfeed.categories import BY_SLUG, CATEGORIES

    counts = categorized_feed(_feed_key(feed))["counts"]
    st.markdown(
        '<h3 class="jp-wz-t">Where do you want to work?</h3>'
        '<p class="jp-wz-d">We picked lanes from your resume. Add or remove any. '
        "The number is how many live listings each lane has right now.</p>",
        unsafe_allow_html=True,
    )
    opts = [c.slug for c in CATEGORIES]
    st.pills(
        "Job categories",
        options=opts,
        selection_mode="multi",
        key="w_lanes",
        format_func=lambda s: f"{BY_SLUG[s].name} · {counts.get(s, 0)}",
    )
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.segmented_control("Job type", JOB_TYPES, key="w_type")
    with c2:
        st.selectbox(
            "Region",
            REGIONS,
            key="w_region",
            help="Listings that don't state a location are always kept.",
        )
    lanes = st.session_state.get("w_lanes") or []
    if not lanes:
        st.info("Pick at least one category to continue.")
    b1, b2, _ = st.columns([2, 2, 5])
    with b1:
        st.button(
            "Next, review",
            type="primary",
            key="wz_next2",
            on_click=_go,
            args=(3,),
            disabled=not lanes,
            width="stretch",
        )
    with b2:
        st.button("Back", key="wz_back2", on_click=_go, args=(1,), width="stretch")


def _plan(feed: dict) -> dict:
    from jobfeed.categories import TECH_SLUGS
    from jobfeed.filters import is_probably_english

    lanes = list(st.session_state.get("w_lanes") or [])
    in_lanes = _jobs_in_lanes(feed, lanes)
    kept = apply_preferences(
        in_lanes,
        st.session_state.get("w_type") or JOB_TYPES[0],
        st.session_state.get("w_region") or REGIONS[0],
    )
    cats = categorized_feed(_feed_key(feed))["by_id"]
    tech = [j for j in kept if cats.get(str(j.get("id"))) in TECH_SLUGS]
    # The tech funnel screens out non-English posts itself; do the same here.
    other = [
        j
        for j in kept
        if cats.get(str(j.get("id"))) not in TECH_SLUGS
        and is_probably_english(str(j.get("title") or ""), str(j.get("description_text") or ""))
    ]
    return {
        "lanes": lanes,
        "total": len(feed.get("jobs") or []),
        "in_lanes": len(in_lanes),
        "kept": len(kept),
        "tech": tech,
        "other": other,
    }


def render_step_review(feed: dict) -> None:
    plan = _plan(feed)
    tech_n, other_n = len(plan["tech"]), len(plan["other"])
    st.markdown(
        '<h3 class="jp-wz-t">Here is what we will rank</h3>'
        '<p class="jp-wz-d">Check the numbers, then rank. You can come back and change your '
        "lanes.</p>"
        '<div class="jp-funnel">'
        f"<div><b>{plan['total']}</b><span>live listings</span></div><i>&rarr;</i>"
        f"<div><b>{plan['in_lanes']}</b><span>in your lanes</span></div><i>&rarr;</i>"
        f"<div><b>{plan['kept']}</b><span>match type and region</span></div></div>"
        '<ul class="jp-rules">'
        f"<li><b>{tech_n}</b> technical listings get the full score and a tier. Before scoring we "
        f"screen "
        "out senior-only posts (staff, principal, director, or 4+ years asked), non-English posts, "
        "non-technical titles, and posts naming fewer than two specific skills.</li>"
        f"<li><b>{other_n}</b> listings in other lanes are ranked by meaning and title, without "
        f"tiers, "
        "because our skill list covers technical skills only.</li></ul>",
        unsafe_allow_html=True,
    )
    b1, b2, _ = st.columns([2, 2, 5])
    with b1:
        if st.button(
            "Rank my jobs",
            type="primary",
            key="rank",
            disabled=not (tech_n or other_n),
            width="stretch",
        ):
            run_ranking(feed, plan)
            if st.session_state.get("step") == 4:
                st.rerun()
    with b2:
        st.button("Back", key="wz_back3", on_click=_go, args=(2,), width="stretch")


def run_ranking(feed: dict, plan: dict) -> None:
    from jobfeed.categories import BY_SLUG
    from jobfeed.insights import skill_payoff, time_saved

    resume = _final_resume()
    st.session_state["resume_final"] = resume
    key = _feed_key(feed)
    results, stats, other = [], {}, []
    try:
        with st.spinner(
            "Ranking your lanes. The first run loads the language model and takes about 20 seconds."
        ):
            if plan["tech"]:
                results, stats = rank_subset(
                    resume, key, tuple(str(j.get("id")) for j in plan["tech"])
                )
            if plan["other"]:
                other = rank_meaning_cached(
                    resume, key, tuple(str(j.get("id")) for j in plan["other"]), 10
                )
    except Exception:
        log.exception("ranking failed")
        st.error(
            "Something went wrong while ranking. Try again, and if it keeps happening, paste the "
            "resume as plain text."
        )
        return
    cats = categorized_feed(key)["by_id"]
    for item in other:
        item["lane"] = BY_SLUG.get(cats.get(item["id"], "other"), BY_SLUG["other"]).name
    all_views = build_views(results)
    # A job where the resume has none of the named skills is not a shortlist
    # pick, whatever its meaning score. Hidden here, counted on screen.
    views = [v for v in all_views if v["skill_overlap"] > 0]
    hidden = len(all_views) - len(views)
    for v in views:
        v["lane"] = BY_SLUG.get(cats.get(v["id"], "other"), BY_SLUG["other"]).name
    shown = len(views) + len(other)
    st.session_state["shortlist"] = {
        "views": views,
        "stats": stats,
        "origin": st.session_state.get("origin", "your resume"),
        "pool": plan["total"],
        "tech_pool": len(plan["tech"]),
        "other": other,
        "payoff": skill_payoff(results),
        "saved": time_saved(plan["total"], shown),
        "lanes": [BY_SLUG[s].name for s in plan["lanes"] if s in BY_SLUG],
        "hidden_zero": hidden,
    }
    remember_run(st.session_state["shortlist"])
    st.session_state["step"] = 4
    st.session_state["scroll_wizard"] = True


def render_wizard(feed: dict) -> None:
    step = int(st.session_state.get("step") or 0)
    if not step:
        return
    _anchor("wizard")
    if st.session_state.pop("scroll_wizard", False):
        _scroll_to_wizard()
    with st.container(border=True, key="wizard_card"):
        st.markdown(stepper_html(step), unsafe_allow_html=True)
        if step == 1:
            render_step_profile()
        elif step == 2:
            render_step_lanes(feed)
        elif step == 3:
            render_step_review(feed)
        elif step == 4 and st.session_state.get("shortlist"):
            render_dashboard(st.session_state["shortlist"])


def _demo_from_url(feed: dict) -> None:
    """Open the dashboard straight from a link, for demos.

    ?demo=ml, ?demo=embedded, ?demo=data, ?demo=frontend or ?demo=software
    loads that sample resume, keeps the suggested lanes and runs the ranking,
    so the page lands on step 4. It runs once per session, so the student can
    still go back and change things.
    """
    want = str(st.query_params.get("demo") or "").strip().lower()
    if not want or st.session_state.get("demo_done") == want:
        return
    name = next((n for n in SAMPLE_RESUMES if n.lower().startswith(want)), None)
    if name is None:
        return
    st.session_state["demo_done"] = want
    st.session_state["sample_choice"] = name
    _use_sample()
    start_wizard(feed)
    if st.session_state.get("step") == 1:
        run_ranking(feed, _plan(feed))
