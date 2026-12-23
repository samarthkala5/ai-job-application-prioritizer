import type { Job, Meta, OtherJob, Shortlist } from "@prioritizer/shared-types";
import { api, download } from "./api";
import { percent, safeUrl, twoDecimals } from "./format";
import type { Trackable } from "./state";

interface Props {
  meta: Meta;
  shortlist: Shortlist;
  origin: string;
  onTrack: (items: Trackable[]) => void;
  /** null when the resume behind this shortlist is no longer in memory. */
  onChangeLanes: (() => void) | null;
  onRestart: () => void;
  run: (label: string, task: () => Promise<void>) => Promise<void>;
}

const jobItem = (v: Job): Trackable => ({
  title: v.title,
  company: v.company,
  url: v.url,
  lane: `${v.lane} · Tier ${v.tier}`,
});

const otherItem = (o: OtherJob): Trackable => ({
  title: o.title,
  company: o.company,
  url: o.url,
  lane: `${o.lane} · ${o.fit}`,
});

const count = (n: number, noun: string) => `${n} ${noun}${n === 1 ? "" : "s"}`;

function Listing({ url, children }: { url: string; children: string }) {
  const href = safeUrl(url);
  return href ? (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ) : null;
}

export function WhyPanel({ job, meta, learn }: { job: Job; meta: Meta; learn: Shortlist["learn"] }) {
  const parts = [
    ["Skill overlap", meta.weights.skill_overlap, job.skill_overlap],
    ["Semantic similarity", meta.weights.semantic, job.semantic],
    ["Experience fit", meta.weights.experience, job.experience],
    ["Title match", meta.weights.title, job.title_match],
  ] as const;
  return (
    <div className="why">
      <p>
        {job.tier_label}. You have {job.matched.length} of{" "}
        {job.matched.length + job.missing_count} skills this listing names.
      </p>
      <h4>Matched skills</h4>
      {job.matched.length ? (
        <ul className="tags">
          {job.matched.map((s) => (
            <li key={s} className="tag have">
              {s}
            </li>
          ))}
        </ul>
      ) : (
        <p>None of the listed skills matched.</p>
      )}
      <h4>Missing skills</h4>
      {job.missing.length ? (
        <ul className="tags">
          {job.missing.map((s) => (
            <li key={s} className="tag miss">
              <Listing url={learn[s] ?? ""}>{s}</Listing>
            </li>
          ))}
        </ul>
      ) : (
        <p>None. You cover every skill it names.</p>
      )}
      {job.effort_chance && job.effort_chance.length > 0 && (
        <>
          <h4>Effort vs. chance</h4>
          <table>
            <thead>
              <tr>
                <th>Skill</th>
                <th>Effort</th>
                <th>Demand</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>
              {job.effort_chance.map((row) => (
                <tr key={row.skill}>
                  <td>{row.skill}</td>
                  <td>
                    {row.effort_weeks ? `${Math.trunc(row.effort_weeks)} wk` : "n/a"}
                    {row.estimated ? " (rough)" : ""}
                  </td>
                  <td>{row.demand ?? "n/a"}</td>
                  <td>{row.verdict ?? "n/a"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="note">Effort and demand are hand-set estimates, not measured data.</p>
        </>
      )}
      <h4>Score breakdown</h4>
      <dl className="scores">
        {parts.map(([name, weight, value]) => (
          <div key={name}>
            <dt>
              {name}, weight {weight.toFixed(2)}
            </dt>
            <dd>{twoDecimals(value)}</dd>
          </div>
        ))}
        <div className="total">
          <dt>Priority score</dt>
          <dd>{twoDecimals(job.score)}</dd>
        </div>
      </dl>
      <p>
        {job.resume_years !== null && `Your resume shows about ${job.resume_years} years. `}
        {job.required_years !== null && `The listing asks for ${job.required_years}+.`}
      </p>
      <p>
        <Listing url={job.url}>{`Open the listing on ${job.source_name}`}</Listing>
      </p>
    </div>
  );
}

export function Results(props: Props) {
  const { meta, shortlist: s, onTrack, run } = props;
  const best = s.payoff[0];
  const hours = s.saved.hours;
  const tierOne = s.views.filter((v) => v.tier === 1).map(jobItem);

  return (
    <section aria-labelledby="results-h">
      <h2 id="results-h">Your Shortlist</h2>
      <p>
        Ranked for {props.origin} in {s.lanes.join(", ") || "your lanes"}.
      </p>
      <dl className="kpis">
        <div>
          <dt>Ranked for you</dt>
          <dd>{s.views.length + s.other.length}</dd>
          <dd className="sub">from {s.pool} listings</dd>
        </div>
        <div>
          <dt>Apply now</dt>
          <dd>{s.tier_counts["1"]}</dd>
          <dd className="sub">Tier 1 jobs</dd>
        </div>
        <div>
          <dt>Reading time saved</dt>
          <dd>{hours} h</dd>
          <dd className="sub">at an assumed {s.saved.minutes_per_posting} min per posting</dd>
        </div>
        <div>
          <dt>Best skill to learn</dt>
          <dd>{best?.skill ?? "None needed"}</dd>
          <dd className="sub">
            {!best
              ? "no gaps in your shortlist"
              : best.upgrades
                ? `moves ${count(best.upgrades, "job")} up a tier`
                : `missing in ${best.jobs} of your jobs`}
          </dd>
        </div>
      </dl>

      {s.payoff.length > 0 && (
        <>
          <h3>Skills with the biggest payoff</h3>
          <ul>
            {s.payoff.map((p) => (
              <li key={p.skill}>
                <Listing url={s.learn[p.skill] ?? ""}>{p.skill}</Listing>: asked for in{" "}
                {count(p.jobs, "shortlisted job")}, moves {p.upgrades} up a tier.{" "}
                {p.effort_weeks ? `About ${count(Math.trunc(p.effort_weeks), "week")} (estimate).` : ""}
              </li>
            ))}
          </ul>
        </>
      )}

      <h3>Technical jobs, ranked and tiered</h3>
      {s.tech_pool > 0 && (
        <p className="note">
          {s.stats.raw_count ?? s.tech_pool} scanned, {s.stats.stage4_count ?? 0} passed screening,{" "}
          {s.views.length} shortlisted.
          {s.hidden_zero > 0 &&
            ` ${s.hidden_zero} hidden where you have none of the skills named.`}
        </p>
      )}
      {s.views.length ? (
        <>
          <button
            onClick={() =>
              void run("Building the CSV...", async () =>
                download(await api.shortlistCsv(s.views), "job_shortlist.csv"),
              )
            }
          >
            Download shortlist (CSV)
          </button>
          <button disabled={!tierOne.length} onClick={() => onTrack(tierOne)}>
            Track all Tier 1
          </button>
          <ol className="jobs" aria-label="Ranked jobs">
            {s.views.map((job, i) => (
              <li key={job.id} data-testid="ranked-job">
                <details>
                  <summary>
                    <span className="rank">{String(i + 1).padStart(2, "0")}</span>
                    <span className="title">
                      {job.title}
                      <small>{job.company}</small>
                    </span>
                    <span className={`tier t${job.tier}`}>Tier {job.tier}</span>
                    <span className="match">{percent(job.skill_overlap)}% skills</span>
                    <span className="missing">{job.missing_count} missing</span>
                    <span className="score">score {twoDecimals(job.score)}</span>
                  </summary>
                  <WhyPanel job={job} meta={meta} learn={s.learn} />
                </details>
                <button aria-label={`Track ${job.title}`} onClick={() => onTrack([jobItem(job)])}>
                  Track
                </button>
              </li>
            ))}
          </ol>
        </>
      ) : (
        <p>
          {s.tech_pool
            ? "None of the technical listings in your lanes were a clear match."
            : "You did not pick a technical lane, so there are no tiers this time."}
        </p>
      )}

      {s.other.length > 0 && (
        <>
          <h3>Your other lanes, ranked by meaning</h3>
          <p className="note">No tiers here: the skill list covers technical roles only.</p>
          <ul className="others">
            {s.other.map((o) => (
              <li key={o.id}>
                <strong>{o.title}</strong> {o.company} · {o.fit} · {percent(o.score)}{" "}
                <Listing url={o.url}>Open listing</Listing>
                <button aria-label={`Track ${o.title}`} onClick={() => onTrack([otherItem(o)])}>
                  Track
                </button>
              </li>
            ))}
          </ul>
        </>
      )}

      {props.onChangeLanes && <button onClick={props.onChangeLanes}>Change lanes</button>}
      <button onClick={props.onRestart}>New resume</button>
    </section>
  );
}
