/**
 * Shapes of the JSON returned by the Python API (api/). Types only, no code.
 * tests/test_api_contract.py checks these field names against real responses.
 */

export type Tier = 1 | 2 | 3;

export interface ScoreBreakdown {
  skill_overlap: number;
  semantic: number | null;
  experience: number | null;
  title_match: number | null;
}

export interface EffortChance {
  skill: string;
  effort_weeks: number | null;
  demand: string | null;
  verdict: string | null;
  estimated: boolean;
}

/** A technical listing with a tier. */
export interface Job extends ScoreBreakdown {
  id: string;
  title: string;
  company: string;
  url: string;
  source: string;
  source_name: string;
  lane: string;
  tier: Tier;
  tier_label: string;
  score: number | null;
  resume_years: number | null;
  required_years: number | null;
  matched: string[];
  missing: string[];
  missing_count: number;
  effort_chance: EffortChance[] | null;
}

/** A non-technical listing, ranked by meaning, no tier. */
export interface OtherJob {
  id: string;
  title: string;
  company: string;
  url: string;
  source: string;
  location: string;
  employment_type: string;
  lane: string;
  score: number;
  meaning: number;
  title_match: number;
  fit: string;
}

export interface SkillPayoff {
  skill: string;
  jobs: number;
  upgrades: number;
  effort_weeks: number | null;
  demand: string | null;
  verdict: string | null;
  estimated: boolean;
}

/** State of the job feed the ranking used. */
export interface Snapshot {
  source: "live" | "snapshot" | "empty";
  fetched_at: string;
  warning: string | null;
  per_source: Record<string, number>;
  count: number;
}

export interface Shortlist {
  views: Job[];
  other: OtherJob[];
  stats: { raw_count?: number; stage4_count?: number; final_count?: number };
  tier_counts: Record<"1" | "2" | "3", number>;
  payoff: SkillPayoff[];
  saved: { skipped: number; minutes: number; hours: number; minutes_per_posting: number };
  lanes: string[];
  hidden_zero: number;
  pool: number;
  in_lanes: number;
  kept: number;
  tech_pool: number;
  learn: Record<string, string>;
  feed: Snapshot;
}

export interface Lane {
  slug: string;
  name: string;
  technical: boolean;
  count: number;
}

export interface Meta {
  offline: boolean;
  feed: Snapshot;
  lanes: Lane[];
  skills: string[];
  job_types: string[];
  regions: string[];
  statuses: string[];
  weights: { skill_overlap: number; semantic: number; experience: number; title: number };
  samples: Record<string, string>;
}

export interface Profile {
  title: string;
  years: number | null;
  skills: string[];
  lanes: string[];
}

/** One tracker row. Keys match the CSV columns of the Streamlit tracker. */
export interface Application {
  Job: string;
  Company: string;
  Lane: string;
  Status: string;
  "Applied on": string | null;
  "Follow up": string | null;
  Notes: string;
  Link: string;
}

export interface TrackerMetrics {
  tracked: number;
  counts: Record<string, number>;
  sent: number;
  reply_rate: number | null;
  due: number;
}

export interface Health {
  status: "ok" | "degraded";
  offline: boolean;
  api: "ok" | "down";
}

export interface RankRequest {
  resume_text: string;
  lanes: string[];
  job_type: string;
  region: string;
  title: string;
  add_skills: string[];
}
