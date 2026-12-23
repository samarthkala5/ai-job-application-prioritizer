import { useState } from "react";
import type { Meta, Profile } from "@prioritizer/shared-types";

export interface Choices {
  title: string;
  add_skills: string[];
  lanes: string[];
  job_type: string;
  region: string;
}

interface Props {
  meta: Meta;
  profile: Profile;
  initial: Choices | null;
  busy: boolean;
  onRank: (choices: Choices) => Promise<void>;
  onRestart: () => void;
}

export function ConfirmStep({ meta, profile, initial, busy, onRank, onRestart }: Props) {
  const [choices, setChoices] = useState<Choices>(
    () =>
      initial ?? {
        title: profile.title,
        add_skills: [],
        lanes: profile.lanes.length ? profile.lanes : ["software"],
        job_type: meta.job_types[0] ?? "Any type",
        region: meta.regions[0] ?? "Anywhere",
      },
  );
  const set = <K extends keyof Choices>(key: K, value: Choices[K]) =>
    setChoices((c) => ({ ...c, [key]: value }));
  const found = new Set([...profile.skills, ...choices.add_skills]);
  const toggle = (slug: string) =>
    set(
      "lanes",
      choices.lanes.includes(slug)
        ? choices.lanes.filter((s) => s !== slug)
        : [...choices.lanes, slug],
    );

  return (
    <section aria-labelledby="confirm-h">
      <h2 id="confirm-h">Is this you?</h2>
      <p>This is what the ranker will read. Fix anything that looks wrong.</p>
      <dl className="facts">
        <div>
          <dt>Role we detected</dt>
          <dd>{profile.title || "Not found"}</dd>
        </div>
        <div>
          <dt>Experience</dt>
          <dd>{profile.years === null ? "Not stated" : `about ${profile.years} years`}</dd>
        </div>
        <div>
          <dt>Skills found</dt>
          <dd>{profile.skills.length}</dd>
        </div>
      </dl>
      <ul className="tags" aria-label="Skills we found">
        {profile.skills.map((s) => (
          <li key={s} className="tag have">
            {s}
          </li>
        ))}
        {choices.add_skills.map((s) => (
          <li key={s} className="tag">
            <button
              aria-label={`Remove ${s}`}
              onClick={() =>
                set(
                  "add_skills",
                  choices.add_skills.filter((x) => x !== s),
                )
              }
            >
              {s} &times;
            </button>
          </li>
        ))}
      </ul>

      <label>
        Target role
        <input value={choices.title} onChange={(e) => set("title", e.target.value)} />
      </label>
      <label>
        Add skills we missed
        <select
          value=""
          onChange={(e) => e.target.value && set("add_skills", [...choices.add_skills, e.target.value])}
        >
          <option value="">Choose from our list</option>
          {meta.skills
            .filter((s) => !found.has(s))
            .map((s) => (
              <option key={s}>{s}</option>
            ))}
        </select>
      </label>

      <fieldset>
        <legend>Job categories, with live listing counts</legend>
        <div className="lanes">
          {meta.lanes
            .filter((l) => l.count > 0 || choices.lanes.includes(l.slug))
            .map((lane) => (
              <label key={lane.slug} className="check">
                <input
                  type="checkbox"
                  checked={choices.lanes.includes(lane.slug)}
                  onChange={() => toggle(lane.slug)}
                />
                {lane.name} · {lane.count}
              </label>
            ))}
        </div>
      </fieldset>

      <label>
        Job type
        <select value={choices.job_type} onChange={(e) => set("job_type", e.target.value)}>
          {meta.job_types.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </label>
      <label>
        Region
        <select value={choices.region} onChange={(e) => set("region", e.target.value)}>
          {meta.regions.map((r) => (
            <option key={r}>{r}</option>
          ))}
        </select>
      </label>

      <button
        className="primary"
        disabled={busy || !choices.lanes.length}
        onClick={() => void onRank(choices)}
      >
        Rank my jobs
      </button>
      <button onClick={onRestart}>Start over</button>
    </section>
  );
}
