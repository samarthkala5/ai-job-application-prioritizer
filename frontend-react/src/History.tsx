import { safeUrl } from "./format";
import { topJobs, type HistoryEntry } from "./state";

export function History({
  entries,
  onOpen,
}: {
  entries: HistoryEntry[];
  onOpen: (entry: HistoryEntry) => void;
}) {
  if (!entries.length) return null;
  return (
    <section aria-labelledby="history-h">
      <h2 id="history-h">Recent analyses</h2>
      <p>Your last runs in this tab. Reopen one without uploading again.</p>
      <div className="cards">
        {entries.map((entry, i) => (
          <article key={i}>
            <p>
              <strong>{entry.when}</strong> · {entry.origin} ·{" "}
              {entry.shortlist.lanes.join(", ") || "your lanes"}
            </p>
            <ol>
              {topJobs(entry.shortlist).map((job) => (
                <li key={job.title + job.company}>
                  <span className="tag">{job.badge}</span>{" "}
                  {safeUrl(job.url) ? (
                    <a href={job.url} target="_blank" rel="noopener noreferrer">
                      {job.title}
                    </a>
                  ) : (
                    job.title
                  )}{" "}
                  {job.company}
                </li>
              ))}
            </ol>
            <button onClick={() => onOpen(entry)}>Open this shortlist</button>
          </article>
        ))}
      </div>
    </section>
  );
}
