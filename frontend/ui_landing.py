"""Landing page sections: nav, hero, proof, how it works, features, FAQ, footer."""

from __future__ import annotations

import streamlit as st
from samples import SAMPLE_RESUMES
from ui_common import (
    GITHUB_URL,
    _anchor,
    _esc,
    _icon,
    _section_head,
)
from ui_feed import (
    _feed_key,
    _use_sample,
    categorized_feed,
    feed_stats,
)
from ui_wizard import (
    start_wizard,
)


def nav_html() -> str:
    links = [
        ("how", "How it works"),
        ("categories", "Categories"),
        ("search", "Search"),
        ("tracker", "Tracker"),
        ("faq", "FAQ"),
    ]
    items = "".join(f'<a href="#{a}">{t}</a>' for a, t in links)
    return (
        '<nav class="jp-nav" aria-label="Main">'
        '<a class="jp-logo" href="#start"><span class="mk">J</span>Job Prioritizer</a>'
        f'<div class="jp-navlinks">{items}</div>'
        '<a class="jp-navcta" href="#start">Upload resume</a></nav>'
    )


def hero_stats_html(feed: dict) -> str:
    s = feed_stats(feed)
    counts = categorized_feed(_feed_key(feed))["counts"] if feed.get("jobs") else {}
    hiring = sum(1 for k, n in counts.items() if n and k != "other")
    return (
        '<div class="jp-stats" aria-label="Job feed status">'
        f'<div class="jp-stat"><span class="n">{s["count"]}</span><span '
        f'class="l">{_esc(s["kind"])}</span></div>'
        f'<div class="jp-stat" title="{_esc(s["source_names"])}"><span class="n '
        f'plain">{s["sources"]}</span>'
        f'<span class="l">{"source" if s["sources"] == 1 else "sources"}</span></div>'
        f'<div class="jp-stat"><span class="n plain">{hiring}</span><span class="l">categories '
        f"hiring</span></div>"
        f'<div class="jp-stat"><span class="n plain">{_esc(s["when"])}</span><span '
        f'class="l">{_esc(s["when_label"])}</span></div>'
        "</div>"
    )


def render_hero(feed: dict) -> None:
    _anchor("start")
    left, right = st.columns([11, 9], gap="large")
    with left:
        st.markdown(
            '<p class="jp-overline">Free · open source · built at SVNIT Surat</p>'
            '<h1 class="jp-display">Which jobs should you apply to first?</h1>'
            '<p class="jp-lede">Upload your resume once. We read today\'s remote listings across '
            "tech, support, sales, design, writing and more, put the best fits first, and show you "
            "which missing skill would open the most doors.</p>"
            f"{hero_stats_html(feed)}"
            '<ul class="jp-ticks">'
            "<li>No sign-up. Your resume is read in memory and never stored.</li>"
            "<li>Every rank comes with its reasons: matched skills, missing skills, score "
            "parts.</li>"
            "<li>Track every application in one place and export it any time.</li></ul>",
            unsafe_allow_html=True,
        )
        if feed.get("warning"):
            st.warning(str(feed["warning"]))
    with right:
        with st.container(border=True, key="resume_card"):
            st.markdown(
                '<p class="jp-card-k">Step 1 of 4</p><p class="jp-card-t">Start with your '
                "resume</p>",
                unsafe_allow_html=True,
            )
            st.file_uploader("Upload a PDF or DOCX", type=["pdf", "docx"], key="resume_file")
            st.text_area(
                "Or paste the text",
                key="resume_text",
                height=120,
                placeholder="Paste your resume here. Plain text is fine.",
            )
            st.selectbox(
                "Or try a sample resume",
                options=list(SAMPLE_RESUMES),
                index=None,
                placeholder="Pick a sample",
                key="sample_choice",
                on_change=_use_sample,
            )
            if st.button("Analyze My Fit", type="primary", key="analyze", width="stretch"):
                start_wizard(feed)
            st.markdown(
                '<p class="jp-fine">Takes about 20 seconds the first time. Scores rank jobs for '
                "your "
                "resume. They are not the odds of getting hired.</p>",
                unsafe_allow_html=True,
            )


def render_proof() -> None:
    st.markdown(
        '<section class="jp-proof" aria-label="What is behind the ranking">'
        '<p class="jp-proof-k">Not a black box. What is behind the ranking:</p>'
        '<div class="jp-proof-grid">'
        "<div><b>+0.09</b><span>NDCG@10 gain of meaning-based matching over keyword matching, "
        "on 150 labelled resume-job pairs</span></div>"
        "<div><b>150</b><span>resume-job pairs labelled across 5 student profiles to test the "
        "ranking</span></div>"
        "<div><b>500+</b><span>automated tests run on every code change</span></div>"
        "<div><b>0</b><span>resumes stored. Your file is read in memory for your session "
        "only</span></div>"
        "</div>"
        '<p class="jp-proof-src">Live listings from public job boards: '
        '<a href="https://www.arbeitnow.com" target="_blank" rel="noopener '
        'noreferrer">Arbeitnow</a>, '
        '<a href="https://remotive.com" target="_blank" rel="noopener noreferrer">Remotive</a> and '
        '<a href="https://jobicy.com" target="_blank" rel="noopener noreferrer">Jobicy</a>.</p>'
        "</section>",
        unsafe_allow_html=True,
    )


def render_how_it_works() -> None:
    _anchor("how")
    _section_head(
        "How it works",
        "Four steps from resume to a plan",
        "You check every step. Nothing is ranked until you confirm what we read.",
    )
    steps = [
        (
            "file",
            "01",
            "Upload your resume",
            "PDF, DOCX or pasted text. We read your title, years of experience and skills.",
        ),
        (
            "check",
            "02",
            "Confirm your profile",
            "Fix the role we detected and add any skill we missed. You stay in control of the "
            "input.",
        ),
        (
            "filter",
            "03",
            "Pick your lanes",
            "Choose job categories, job type and region. Screening removes senior-only, "
            '<span class="nw">non-English</span> and off-target posts.',
        ),
        (
            "layers",
            "04",
            "Get a ranked plan",
            "Up to 12 jobs in three tiers, the skill with the biggest payoff, and a tracker for "
            "every application.",
        ),
    ]
    cards = "".join(
        f'<div class="jp-step-card">{_icon(ic)}<span '
        f'class="k">{k}</span><h3>{t}</h3><p>{d}</p></div>'
        for ic, k, t, d in steps
    )
    st.markdown(f'<div class="jp-steps4">{cards}</div>', unsafe_allow_html=True)


def render_features() -> None:
    _section_head(
        "What you get",
        "Spend your evenings on the right applications",
        "Built for students and anyone looking for remote work, in any sector.",
    )
    feats = [
        (
            "activity",
            "Live listings, every visit",
            "Pulled from three public job boards and refreshed every 15 "
            "minutes. If the boards are down, you see a saved copy and a clear notice.",
        ),
        (
            "filter",
            "Screening that saves time",
            "Senior-only, non-English and off-target posts are removed "
            "before anything is ranked, so the shortlist is short for a reason.",
        ),
        (
            "layers",
            "Three tiers, one decision",
            "Apply now, apply after learning one skill, or leave for later. "
            "Each tier has a written rule you can check.",
        ),
        (
            "target",
            "Skill gaps you can act on",
            "Every job shows the skills you have and the ones you lack. "
            "The dashboard names the one skill that moves the most jobs up a tier.",
        ),
        (
            "trend",
            "Effort vs. chance",
            "For each missing skill: rough weeks to learn it, how often jobs ask "
            "for it, and a verdict. Quick win, worth it, or skip for now.",
        ),
        (
            "clipboard",
            "Application tracker",
            "Save jobs, move them from applied to interview to offer, set "
            "follow-up dates, add notes, and export the whole list as CSV.",
        ),
    ]
    cards = "".join(
        f'<div class="jp-feat">{_icon(ic)}<h3>{t}</h3><p>{d}</p></div>' for ic, t, d in feats
    )
    st.markdown(f'<div class="jp-feats">{cards}</div>', unsafe_allow_html=True)


def render_reasons() -> None:
    reasons = [
        (
            "shield",
            "Real listings only",
            "Every job links to the original posting on a public job board. "
            "We don't write or host listings ourselves.",
        ),
        (
            "clock",
            "Hours back every week",
            "Reading 200 postings at 4 minutes each is over 13 hours. "
            "The shortlist cuts that to the dozen worth reading.",
        ),
        (
            "lock",
            "Private by design",
            "No account, no email, no stored resume. Your tracker stays in "
            "your browser session until you export it.",
        ),
        (
            "search",
            "Open about its method",
            "The scoring formula, tier rules and test results are published "
            "with the source code, failures included.",
        ),
    ]
    cards = "".join(
        f'<div class="jp-reason">{_icon(ic)}<div><h3>{t}</h3><p>{d}</p></div></div>'
        for ic, t, d in reasons
    )
    st.markdown(
        '<section class="jp-band"><div class="jp-sec-head"><p class="jp-overline">Why job seekers '
        "use it</p>"
        '<h2 class="jp-h2">Less scrolling, better applications</h2></div>'
        f'<div class="jp-reasons">{cards}</div></section>',
        unsafe_allow_html=True,
    )


def render_faq() -> None:
    _anchor("faq")
    _section_head("FAQ", "Questions people ask")
    faqs = [
        (
            "Is it free? Do I need an account?",
            "Yes, it is free, and no, there is no account. The code is open source on GitHub.",
        ),
        (
            "What happens to my resume?",
            "It is read in memory to rank jobs during your visit. It is not saved, logged or sent "
            "anywhere else.",
        ),
        (
            "Which jobs does it cover?",
            "Remote and hybrid listings from Arbeitnow, Remotive and Jobicy, across tech, support, "
            "sales, "
            "marketing, design, writing, finance, healthcare and more.",
        ),
        (
            "How are technical and non-technical jobs ranked?",
            "Technical lanes use the full score: 0.40 skill overlap, 0.30 meaning, 0.20 "
            "experience, 0.10 title, "
            "then three tiers. Other lanes are ranked by meaning and title, because our skill list "
            "covers "
            "technical skills only. The dashboard labels which is which.",
        ),
        (
            "Is a high score a promise of an interview?",
            "No. Scores rank jobs for your resume. They are not hiring odds, and they say nothing "
            "about you as a "
            "candidate.",
        ),
        (
            "Does the tracker remember my jobs?",
            "For this browser session. Use Export CSV to keep it and Import CSV to bring it back "
            "next time.",
        ),
    ]
    items = "".join(
        f'<details class="jp-faq"><summary>{_esc(q)}</summary><p>{_esc(a)}</p></details>'
        for q, a in faqs
    )
    st.markdown(f'<div class="jp-faqs">{items}</div>', unsafe_allow_html=True)


def render_cta() -> None:
    st.markdown(
        '<section class="jp-cta"><h2>Your next application should be your best one.</h2>'
        "<p>Upload a resume and get a ranked plan in under a minute.</p>"
        '<a href="#start" class="jp-cta-btn">Start with your resume</a></section>',
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(
        '<footer class="jp-foot"><div class="jp-foot-grid">'
        '<div><p class="jp-logo plain"><span class="mk">J</span>Job Prioritizer</p>'
        "<p>An open, explainable job-ranking tool for job seekers.</p></div>"
        '<div><h4>Product</h4><a href="#how">How it works</a><a href="#categories">Categories</a>'
        '<a href="#search">Search</a><a href="#tracker">Tracker</a><a href="#faq">FAQ</a></div>'
        '<div><h4>Data</h4><a href="https://www.arbeitnow.com" target="_blank" rel="noopener '
        'noreferrer">Arbeitnow</a>'
        '<a href="https://remotive.com" target="_blank" rel="noopener noreferrer">Remotive</a>'
        '<a href="https://jobicy.com" target="_blank" rel="noopener noreferrer">Jobicy</a>'
        f'<a href="{GITHUB_URL}" target="_blank" rel="noopener noreferrer">View source on '
        f"GitHub</a></div>"
        '</div><p class="jp-credit">B.Tech project, Department of Electronics and Communication '
        "Engineering, SVNIT Surat. Samarth Kala (U23EC132), Pradnya Pagare (U23EC039), "
        "Princy Shekhaliya (U23EC067). Guide: Prof. PK Shah.</p></footer>",
        unsafe_allow_html=True,
    )
