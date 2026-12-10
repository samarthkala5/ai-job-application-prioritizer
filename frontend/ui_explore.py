"""Search and category browsing sections of the landing page."""

from __future__ import annotations

import streamlit as st
from ui_common import (
    _anchor,
    _esc,
    _section_head,
)
from ui_feed import (
    _feed_key,
    _jobs_in_lanes,
    categorized_feed,
    rank_meaning_cached,
)
from ui_views import (
    _job_rows_html,
)


def render_search(feed: dict) -> None:
    _anchor("search")
    _section_head(
        "Search",
        "Search today's remote listings",
        "Type a role, a skill or a company. Results come from the live feed you see above.",
    )
    from jobfeed.categories import BY_SLUG, CATEGORIES

    c1, c2 = st.columns([3, 2], gap="medium")
    with c1:
        query = st.text_input(
            "Search listings",
            key="search_q",
            placeholder="For example: data entry, React, customer support",
        )
    with c2:
        names = ["Any category"] + [c.name for c in CATEGORIES]
        cat_name = st.selectbox("Category", names, key="search_cat")
    query = (query or "").strip()
    if not query and cat_name == "Any category":
        st.markdown(
            '<p class="jp-note">Start typing to see matching listings.</p>', unsafe_allow_html=True
        )
        return
    jobs = feed.get("jobs") or []
    if cat_name != "Any category":
        slug = next((c.slug for c in CATEGORIES if c.name == cat_name), None)
        jobs = _jobs_in_lanes(feed, [slug]) if slug else jobs
    if query:
        words = [w.lower() for w in query.split() if w]

        def hit(j: dict) -> int:
            title = str(j.get("title") or "").lower()
            body = f"{j.get('company') or ''} {j.get('description_text') or ''}".lower()
            if not all(w in title or w in body for w in words):
                return 0
            return 2 + sum(w in title for w in words)

        scored = [(hit(j), i, j) for i, j in enumerate(jobs)]
        jobs = [j for s, _, j in sorted((x for x in scored if x[0]), key=lambda x: (-x[0], x[1]))]
    total = len(jobs)
    st.markdown(
        f'<p class="jp-count"><b>{total}</b> listing{"s" if total != 1 else ""} found'
        f"{' · showing the first 15' if total > 15 else ''}</p>"
        + _job_rows_html(
            jobs[:15], empty="Nothing matches yet. Try a shorter word or another category."
        ),
        unsafe_allow_html=True,
    )
    _ = BY_SLUG  # keep import for type hints in older Pythons


def categories_grid_html(counts: dict) -> str:
    from jobfeed.categories import CATEGORIES, GROUPS

    cols = []
    for group in GROUPS:
        items = []
        for c in CATEGORIES:
            if c.group != group:
                continue
            n = counts.get(c.slug, 0)
            cls = "jp-cat" + ("" if n else " zero")
            items.append(f'<li class="{cls}"><span>{_esc(c.name)}</span><b>{n}</b></li>')
        cols.append(f'<div class="jp-catcol"><h3>{_esc(group)}</h3><ul>{"".join(items)}</ul></div>')
    return f'<div class="jp-catgrid">{"".join(cols)}</div>'


def render_categories(feed: dict) -> None:
    _anchor("categories")
    from jobfeed.categories import BY_SLUG, CATEGORIES

    data = categorized_feed(_feed_key(feed)) if feed.get("jobs") else {"counts": {}, "by_id": {}}
    counts = data["counts"]
    total = sum(counts.values())
    _section_head(
        "Explore",
        "Explore remote job categories",
        f"{total} live listings sorted into {len(CATEGORIES)} categories. "
        "Numbers update with the feed; a grey zero means no listing in that category right now.",
    )
    st.markdown(categories_grid_html(counts), unsafe_allow_html=True)

    live = [c.slug for c in CATEGORIES if counts.get(c.slug)]
    if not live:
        return
    st.markdown(
        '<p class="jp-h3" style="margin-top:1.6rem">Open a category</p>', unsafe_allow_html=True
    )
    pick = st.pills(
        "Open a category",
        options=live,
        format_func=lambda s: f"{BY_SLUG[s].name} · {counts.get(s, 0)}",
        key="cat_pick",
        label_visibility="collapsed",
    )
    if not pick:
        return
    jobs = _jobs_in_lanes(feed, [pick])
    resume = st.session_state.get("resume_final")
    if resume:
        with st.spinner("Sorting this category by fit with your resume..."):
            ranked = rank_meaning_cached(
                resume, _feed_key(feed), tuple(str(j.get("id")) for j in jobs), 12
            )
        st.markdown(
            f'<p class="jp-count"><b>{len(jobs)}</b> in {_esc(BY_SLUG[pick].name)}, sorted by how '
            f"closely "
            "each listing matches your resume</p>" + _job_rows_html(ranked, show_fit=True),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<p class="jp-count"><b>{len(jobs)}</b> in {_esc(BY_SLUG[pick].name)} · upload your '
            f"resume "
            "to sort them by fit</p>" + _job_rows_html(jobs[:12]),
            unsafe_allow_html=True,
        )
