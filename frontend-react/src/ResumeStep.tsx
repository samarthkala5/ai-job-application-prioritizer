import { useState } from "react";
import type { Meta } from "@prioritizer/shared-types";
import { api } from "./api";

interface Props {
  meta: Meta;
  busy: boolean;
  onAnalyze: (text: string, origin: string) => Promise<void>;
  run: (label: string, task: () => Promise<void>) => Promise<void>;
}

export function ResumeStep({ meta, busy, onAnalyze, run }: Props) {
  const [text, setText] = useState("");
  const [origin, setOrigin] = useState("your pasted resume");

  return (
    <section aria-labelledby="resume-h">
      <h2 id="resume-h">Your resume</h2>
      <label>
        Upload a PDF or DOCX
        <input
          type="file"
          accept=".pdf,.docx"
          disabled={busy}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            void run("Reading your file...", async () => {
              setText(await api.parseResume(file));
              setOrigin(file.name);
            });
          }}
        />
      </label>
      <label>
        Or paste the text
        <textarea
          rows={10}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setOrigin("your pasted resume");
          }}
        />
      </label>
      <label>
        Or try a sample resume
        <select
          value=""
          onChange={(e) => {
            const name = e.target.value;
            const sample = meta.samples[name];
            if (!sample) return;
            setText(sample.trim());
            setOrigin(`the ${name} sample`);
          }}
        >
          <option value="">Choose a sample</option>
          {Object.keys(meta.samples).map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <button
        className="primary"
        disabled={busy}
        onClick={() => void onAnalyze(text.trim(), origin)}
      >
        Analyze My Fit
      </button>
    </section>
  );
}
