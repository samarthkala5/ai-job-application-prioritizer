/* History and tracker rows kept in memory, as the Streamlit session does. */
import type { Application, Shortlist } from "@prioritizer/shared-types";

export interface HistoryEntry {
  when: string;
  origin: string;
  shortlist: Shortlist;
}

export interface TopJob {
  title: string;
  company: string;
  url: string;
  badge: string;
}

export const HISTORY_LIMIT = 3;

/** Best jobs of a shortlist: tiered technical jobs first, then other lanes. */
export function topJobs(shortlist: Shortlist, n = 3): TopJob[] {
  return [
    ...shortlist.views.map((v) => ({
      title: v.title,
      company: v.company,
      url: v.url,
      badge: `Tier ${v.tier}`,
    })),
    ...shortlist.other.map((o) => ({
      title: o.title,
      company: o.company,
      url: o.url,
      badge: o.fit,
    })),
  ].slice(0, n);
}

/** Newest first. A rerun of the same resume and lanes replaces the old record. */
export function addHistory(history: HistoryEntry[], entry: HistoryEntry): HistoryEntry[] {
  const key = (h: HistoryEntry) => JSON.stringify([h.origin, h.shortlist.lanes]);
  return [entry, ...history.filter((h) => key(h) !== key(entry))].slice(0, HISTORY_LIMIT);
}

export interface Trackable {
  title: string;
  company: string;
  url: string;
  lane: string;
}

export const emptyRow = (): Application => ({
  Job: "",
  Company: "",
  Lane: "",
  Status: "Saved",
  "Applied on": null,
  "Follow up": null,
  Notes: "",
  Link: "",
});

/** Add jobs, skipping ones already tracked (same link and title). */
export function addToTracker(rows: Application[], items: Trackable[]): Application[] {
  const have = new Set(rows.map((r) => JSON.stringify([r.Link, r.Job])));
  const added: Application[] = [];
  for (const item of items) {
    const key = JSON.stringify([item.url, item.title]);
    if (have.has(key)) continue;
    have.add(key);
    added.push({
      ...emptyRow(),
      Job: item.title || "Untitled role",
      Company: item.company,
      Lane: item.lane,
      Link: item.url,
    });
  }
  return [...rows, ...added];
}
