"""Application tracker: session state, KPIs, CSV import/export and its section."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta

import streamlit as st
from ui_common import (
    TRACK_COLUMNS,
    TRACK_STATUSES,
    _anchor,
    _section_head,
    csv_safe,
    csv_unsafe,
)


def _tracker_rows() -> list[dict]:
    return list(st.session_state.get("tracker_base") or [])


def _editor_key() -> str:
    return f"tracker_editor_{st.session_state.get('tracker_ver', 0)}"


def _fold_editor_edits(rows: list[dict]) -> list[dict]:
    """Apply the data editor's pending edits to rows (edits, adds, deletes)."""
    state = st.session_state.get(_editor_key())
    if not isinstance(state, dict):
        return rows
    rows = [dict(r) for r in rows]
    for idx, changes in (state.get("edited_rows") or {}).items():
        i = int(idx)
        if 0 <= i < len(rows):
            rows[i].update(changes)
    for added in state.get("added_rows") or []:
        row = {c: "" for c in TRACK_COLUMNS}
        row["Status"] = "Saved"
        row.update(added)
        rows.append(row)
    deleted = {int(i) for i in (state.get("deleted_rows") or [])}
    return [r for i, r in enumerate(rows) if i not in deleted]


def _set_tracker(rows: list[dict]) -> None:
    st.session_state["tracker_base"] = rows
    st.session_state["tracker_ver"] = st.session_state.get("tracker_ver", 0) + 1


def add_to_tracker(items: list[dict]) -> int:
    """Add jobs to the tracker, skipping links already tracked. Returns count added."""
    rows = _fold_editor_edits(_tracker_rows())
    have = {(r.get("Link") or "", r.get("Job") or "") for r in rows}
    added = 0
    for item in items:
        key = (item.get("url") or "", item.get("title") or "")
        if key in have:
            continue
        rows.append(
            {
                "Job": item.get("title") or "Untitled role",
                "Company": item.get("company") or "",
                "Lane": item.get("lane") or "",
                "Status": "Saved",
                "Applied on": None,
                "Follow up": None,
                "Notes": "",
                "Link": item.get("url") or "",
            }
        )
        have.add(key)
        added += 1
    _set_tracker(rows)
    return added


def _to_date(value: object) -> date | None:

    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def tracker_metrics(rows: list[dict], today: date | None = None) -> dict:
    """Counts for the tracker KPIs. Reply rate = (interview + offer) / applications sent."""

    today = today or date.today()
    counts = {s: 0 for s in TRACK_STATUSES}
    due = 0
    for r in rows:
        status = r.get("Status") if r.get("Status") in counts else "Saved"
        counts[status] += 1
        fu = _to_date(r.get("Follow up"))
        if (
            fu is not None
            and status in ("Saved", "Applied", "Interview")
            and fu <= today + timedelta(days=2)
        ):
            due += 1
    sent = counts["Applied"] + counts["Interview"] + counts["Offer"] + counts["Rejected"]
    replies = counts["Interview"] + counts["Offer"]
    return {
        "tracked": len(rows),
        "counts": counts,
        "sent": sent,
        "reply_rate": (replies / sent) if sent else None,
        "due": due,
    }


def tracker_csv(rows: list[dict]) -> bytes:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=TRACK_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        clean = {}
        for c in TRACK_COLUMNS:
            v = r.get(c)
            if c in ("Applied on", "Follow up"):
                d = _to_date(v)
                clean[c] = d.isoformat() if d else ""
            else:
                clean[c] = "" if v is None else v
        writer.writerow({c: csv_safe(v) for c, v in clean.items()})
    return out.getvalue().encode("utf-8")


def tracker_from_csv(data: bytes) -> list[dict]:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
    rows = []
    for raw in reader:
        row = {c: csv_unsafe((raw.get(c) or "").strip()) for c in TRACK_COLUMNS}
        if not row["Job"]:
            continue
        if row["Status"] not in TRACK_STATUSES:
            row["Status"] = "Saved"
        for c in ("Applied on", "Follow up"):
            row[c] = _to_date(row[c])
        rows.append(row)
    return rows


def tracker_pipeline_html(metrics: dict) -> str:
    counts = metrics["counts"]
    total = max(metrics["tracked"], 1)
    segs = "".join(
        f'<div class="st s{i}"><b>{counts[s]}</b><span>{s}</span>'
        f'<i style="width:{round(counts[s] / total * 100)}%"></i></div>'
        for i, s in enumerate(TRACK_STATUSES)
    )
    return f'<div class="jp-trackpipe">{segs}</div>'


def render_tracker() -> None:
    import pandas as pd

    _anchor("tracker")
    _section_head(
        "Tracker",
        "Track every application",
        "Save jobs from your dashboard or add your own rows. Change the status as you hear back.",
    )
    rows = _fold_editor_edits(_tracker_rows())
    m = tracker_metrics(rows)
    rate = f"{round(m['reply_rate'] * 100)}%" if m["reply_rate"] is not None else "n/a"
    cards = [
        ("Tracked", str(m["tracked"]), "jobs in your list"),
        ("Applications sent", str(m["sent"]), "applied or further"),
        ("Reply rate", rate, "interviews and offers per application"),
        ("Follow-ups due", str(m["due"]), "within the next 2 days"),
    ]
    st.markdown(
        '<div class="jp-kpis">'
        + "".join(
            f'<div class="jp-kpi"><span class="l">{label}</span><b>{v}</b><span '
            f'class="s">{s}</span></div>'
            for label, v, s in cards
        )
        + "</div>"
        + tracker_pipeline_html(m),
        unsafe_allow_html=True,
    )

    base = _tracker_rows()
    df = pd.DataFrame(base, columns=TRACK_COLUMNS)
    for c in ("Applied on", "Follow up"):
        df[c] = pd.to_datetime(df[c], errors="coerce").dt.date
    st.data_editor(
        df,
        key=_editor_key(),
        num_rows="dynamic",
        width="stretch",
        hide_index=True,
        column_config={
            "Job": st.column_config.TextColumn("Job", required=True, width="large"),
            "Company": st.column_config.TextColumn("Company"),
            "Lane": st.column_config.TextColumn("Lane", disabled=False),
            "Status": st.column_config.SelectboxColumn(
                "Status", options=TRACK_STATUSES, required=True, default="Saved"
            ),
            "Applied on": st.column_config.DateColumn("Applied on", format="D MMM YYYY"),
            "Follow up": st.column_config.DateColumn("Follow up", format="D MMM YYYY"),
            "Notes": st.column_config.TextColumn("Notes", width="medium"),
            "Link": st.column_config.LinkColumn("Link", display_text="Open"),
        },
    )
    if not rows:
        st.markdown(
            '<p class="jp-note">Your tracker is empty. Rank your resume and press '
            '"Add to tracker", or add a row yourself with the + below the table.</p>',
            unsafe_allow_html=True,
        )
    c1, c2 = st.columns([2, 7], vertical_alignment="top")
    with c1:
        st.download_button(
            "Export CSV",
            data=tracker_csv(rows),
            file_name="application_tracker.csv",
            mime="text/csv",
            key="tracker_export",
            disabled=not rows,
            width="stretch",
        )
    with c2:
        with st.expander("Import a saved tracker (CSV)"):
            up = st.file_uploader(
                "Tracker CSV", type=["csv"], key="tracker_import", label_visibility="collapsed"
            )
            if up is not None and st.session_state.get("tracker_import_done") != up.file_id:
                imported = tracker_from_csv(up.getvalue())
                _set_tracker(_fold_editor_edits(_tracker_rows()) + imported)
                st.session_state["tracker_import_done"] = up.file_id
                st.toast(f"Imported {len(imported)} rows.")
                st.rerun()
    st.markdown(
        '<p class="jp-fine">The tracker lives in this browser tab. Export it before you close the '
        "page if you want to keep it.</p>",
        unsafe_allow_html=True,
    )
