import { useEffect, useState } from "react";
import type { Application, Meta, Profile, Shortlist } from "@prioritizer/shared-types";
import { api } from "./api";
import { ConfirmStep, type Choices } from "./ConfirmStep";
import { History } from "./History";
import { Results } from "./Results";
import { ResumeStep } from "./ResumeStep";
import { addHistory, addToTracker, type HistoryEntry, type Trackable } from "./state";
import { Tracker } from "./Tracker";

interface Resume {
  text: string;
  origin: string;
}

export function FeedBadge({ meta, shortlist }: { meta: Meta; shortlist: Shortlist | null }) {
  const feed = shortlist?.feed ?? meta.feed;
  const date = feed.fetched_at ? new Date(feed.fetched_at).toLocaleString() : "an unknown date";
  if (meta.offline) {
    return (
      <p className="badge offline" role="status">
        Offline mode: {feed.count} listings from the saved snapshot of {date}. Job boards are not
        called.
      </p>
    );
  }
  if (feed.source !== "live") {
    return (
      <p className="badge offline" role="status">
        {feed.warning ?? "The job boards did not answer."}
      </p>
    );
  }
  return (
    <p className="badge" role="status">
      Live: {feed.count} listings, fetched {date}.{feed.warning ? ` ${feed.warning}` : ""}
    </p>
  );
}

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [resume, setResume] = useState<Resume | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [shown, setShown] = useState<{ shortlist: Shortlist; origin: string } | null>(null);
  const [choices, setChoices] = useState<Choices | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [rows, setRows] = useState<Application[]>([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.meta().then(setMeta, (e: Error) => setError(e.message));
  }, []);

  async function run(label: string, task: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await task();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const analyze = (text: string, origin: string) =>
    run("Reading your resume...", async () => {
      const found = await api.profile(text);
      setResume({ text, origin });
      setProfile(found);
      setChoices(null);
      setShown(null);
    });

  const rank = (next: Choices) =>
    run("Ranking your lanes. The first run loads the language model.", async () => {
      if (!resume) return;
      setChoices(next);
      const result = await api.rank({ resume_text: resume.text, ...next });
      setShown({ shortlist: result, origin: resume.origin });
      const when = new Date().toTimeString().slice(0, 5);
      setHistory((h) => addHistory(h, { when, origin: resume.origin, shortlist: result }));
    });

  const track = (items: Trackable[]) => setRows((current) => addToTracker(current, items));

  function restart() {
    setResume(null);
    setProfile(null);
    setChoices(null);
    setShown(null);
    setError("");
  }

  return (
    <main>
      <header>
        <h1>Which jobs should you apply to first?</h1>
        <p>
          Your resume is sent to the server that runs this app, ranked in memory and not stored by
          it. Scores rank jobs for one resume. They are not hiring odds.
        </p>
        {meta && <FeedBadge meta={meta} shortlist={shown?.shortlist ?? null} />}
      </header>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {busy && (
        <p className="busy" role="status">
          {busy}
        </p>
      )}

      {meta && !profile && !shown && (
        <ResumeStep meta={meta} busy={!!busy} onAnalyze={analyze} run={run} />
      )}
      {meta && profile && !shown && (
        <ConfirmStep
          meta={meta}
          profile={profile}
          initial={choices}
          busy={!!busy}
          onRank={rank}
          onRestart={restart}
        />
      )}
      {meta && shown && (
        <Results
          meta={meta}
          shortlist={shown.shortlist}
          origin={shown.origin}
          onTrack={track}
          onChangeLanes={profile ? () => setShown(null) : null}
          onRestart={restart}
          run={run}
        />
      )}

      <History
        entries={history}
        onOpen={(entry) => {
          // The resume on screen may not be the one behind this shortlist.
          if (entry.origin !== resume?.origin) {
            setResume(null);
            setProfile(null);
            setChoices(null);
          }
          setShown({ shortlist: entry.shortlist, origin: entry.origin });
        }}
      />
      {meta && <Tracker statuses={meta.statuses} rows={rows} setRows={setRows} run={run} />}
    </main>
  );
}
