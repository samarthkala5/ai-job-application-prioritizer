import { useEffect, useState } from "react";
import type { Application, TrackerMetrics } from "@prioritizer/shared-types";
import { api, download } from "./api";
import { safeUrl } from "./format";
import { emptyRow } from "./state";

interface Props {
  statuses: string[];
  rows: Application[];
  setRows: (update: (rows: Application[]) => Application[]) => void;
  run: (label: string, task: () => Promise<void>) => Promise<void>;
}

export function Tracker({ statuses, rows, setRows, run }: Props) {
  const [metrics, setMetrics] = useState<TrackerMetrics | null>(null);
  // Counts depend only on status and follow-up date, so typing notes sends nothing.
  const counted = JSON.stringify(rows.map((r) => [r.Status, r["Follow up"]]));

  useEffect(() => {
    let current = true;
    api.trackerMetrics(rows).then(
      (m) => current && setMetrics(m),
      () => current && setMetrics(null),
    );
    return () => {
      current = false;
    };
    // rows is left out on purpose: see `counted` above.
  }, [counted]);

  const update = (index: number, patch: Partial<Application>) =>
    setRows((all) => all.map((r, i) => (i === index ? { ...r, ...patch } : r)));

  const textCell = (row: Application, i: number, key: "Job" | "Company" | "Lane" | "Notes") => (
    <input
      aria-label={`${key}, row ${i + 1}`}
      value={row[key]}
      onChange={(e) => update(i, { [key]: e.target.value })}
    />
  );
  const dateCell = (row: Application, i: number, key: "Applied on" | "Follow up") => (
    <input
      type="date"
      aria-label={`${key}, row ${i + 1}`}
      value={row[key] ?? ""}
      onChange={(e) => update(i, { [key]: e.target.value || null })}
    />
  );

  return (
    <section aria-labelledby="tracker-h">
      <h2 id="tracker-h">Track every application</h2>
      <dl className="kpis">
        <div>
          <dt>Tracked</dt>
          <dd data-testid="tracked">{metrics?.tracked ?? rows.length}</dd>
        </div>
        <div>
          <dt>Applications sent</dt>
          <dd data-testid="sent">{metrics?.sent ?? 0}</dd>
        </div>
        <div>
          <dt>Reply rate</dt>
          <dd>
            {metrics?.reply_rate == null ? "n/a" : `${Math.round(metrics.reply_rate * 100)}%`}
          </dd>
        </div>
        <div>
          <dt>Follow-ups due</dt>
          <dd>{metrics?.due ?? 0}</dd>
        </div>
      </dl>

      {rows.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["Job", "Company", "Lane", "Status", "Applied on", "Follow up", "Notes", "Link", ""].map(
                  (h) => (
                    <th key={h}>{h}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  <td>{textCell(row, i, "Job")}</td>
                  <td>{textCell(row, i, "Company")}</td>
                  <td>{textCell(row, i, "Lane")}</td>
                  <td>
                    <select
                      aria-label={`Status, row ${i + 1}`}
                      value={row.Status}
                      onChange={(e) => update(i, { Status: e.target.value })}
                    >
                      {statuses.map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                    </select>
                  </td>
                  <td>{dateCell(row, i, "Applied on")}</td>
                  <td>{dateCell(row, i, "Follow up")}</td>
                  <td>{textCell(row, i, "Notes")}</td>
                  <td>
                    {safeUrl(row.Link) && (
                      <a href={row.Link} target="_blank" rel="noopener noreferrer">
                        Open
                      </a>
                    )}
                  </td>
                  <td>
                    <button
                      aria-label={`Delete row ${i + 1}`}
                      onClick={() => setRows((all) => all.filter((_, x) => x !== i))}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <button onClick={() => setRows((all) => [...all, emptyRow()])}>Add a row</button>
      <button
        disabled={!rows.length}
        onClick={() =>
          void run("Building the CSV...", async () =>
            download(await api.trackerCsv(rows), "application_tracker.csv"),
          )
        }
      >
        Export CSV
      </button>
      <label>
        Import a saved tracker (CSV)
        <input
          type="file"
          accept=".csv"
          onChange={(e) => {
            const input = e.target;
            const file = input.files?.[0];
            if (!file) return;
            void run("Importing...", async () => {
              const imported = await api.importTracker(file);
              setRows((all) => [...all, ...imported]);
              input.value = "";
            });
          }}
        />
      </label>
      <p className="note">
        The tracker lives in this browser tab. Export it before you close the page if you want to
        keep it.
      </p>
    </section>
  );
}
