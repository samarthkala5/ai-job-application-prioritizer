import type { Job, Meta, Profile, Shortlist, Snapshot } from "@prioritizer/shared-types";

export const feed: Snapshot = {
  source: "snapshot",
  fetched_at: "2026-12-06T22:30:00+00:00",
  warning: "Showing cached snapshot from 6 Dec 2026.",
  per_source: { arbeitnow: 2 },
  count: 2,
};

export const meta: Meta = {
  offline: true,
  feed,
  lanes: [{ slug: "software", name: "Software Engineering", technical: true, count: 2 }],
  skills: ["Python", "Docker", "Rust"],
  job_types: ["Any type", "Internship"],
  regions: ["Anywhere", "Europe"],
  statuses: ["Saved", "Applied", "Interview", "Offer", "Rejected"],
  weights: { skill_overlap: 0.4, semantic: 0.3, experience: 0.2, title: 0.1 },
  samples: { "Software developer": "John Doe\nSoftware Developer\nPython and Docker, 4 years." },
};

export const profile: Profile = {
  title: "Software Developer",
  years: 4,
  skills: ["Python"],
  lanes: ["software"],
};

const job = (patch: Partial<Job>): Job => ({
  id: "1",
  title: "Backend Engineer",
  company: "Acme",
  url: "https://example.com/1",
  source: "remotive",
  source_name: "Remotive",
  lane: "Software Engineering",
  tier: 2,
  tier_label: "Good fit, learn a skill",
  score: 0.4714,
  skill_overlap: 0.625,
  semantic: 0.5,
  experience: 1,
  title_match: 0.25,
  resume_years: 4,
  required_years: null,
  matched: ["Python"],
  missing: ["Docker"],
  missing_count: 1,
  effort_chance: [
    { skill: "Docker", effort_weeks: 2, demand: "high", verdict: "Quick win", estimated: false },
  ],
  ...patch,
});

export const shortlist: Shortlist = {
  // The server's order. The app must not reorder, even by score.
  views: [
    job({}),
    job({ id: "2", title: "Data Engineer", tier: 3, score: 0.9, url: "javascript:alert(1)" }),
  ],
  other: [],
  stats: { raw_count: 2, stage4_count: 2, final_count: 2 },
  tier_counts: { "1": 0, "2": 1, "3": 1 },
  payoff: [
    {
      skill: "Docker",
      jobs: 2,
      upgrades: 1,
      effort_weeks: 2,
      demand: "high",
      verdict: "Quick win",
      estimated: false,
    },
  ],
  saved: { skipped: 0, minutes: 0, hours: 0, minutes_per_posting: 4 },
  lanes: ["Software Engineering"],
  hidden_zero: 0,
  pool: 2,
  in_lanes: 2,
  kept: 2,
  tech_pool: 2,
  learn: { Docker: "https://www.google.com/search?q=Learn+Docker+fast" },
  feed,
};
