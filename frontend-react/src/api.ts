import type {
  Application,
  Job,
  Meta,
  Profile,
  RankRequest,
  Shortlist,
  TrackerMetrics,
} from "@prioritizer/shared-types";

async function call(url: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch {
    throw new Error("The server is not reachable.");
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { error?: string } | null;
    throw new Error(body?.error ?? `The request failed (${res.status}).`);
  }
  return res;
}

const post = (url: string, body: unknown) =>
  call(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });

const postFile = (url: string, file: File) =>
  call(url, { method: "POST", headers: { "content-type": "application/octet-stream" }, body: file });

export const api = {
  meta: async (): Promise<Meta> => (await call("/api/meta")).json(),

  /** Only the file type is sent, not the file name. */
  async parseResume(file: File): Promise<string> {
    const kind = file.name.split(".").pop()?.toLowerCase() ?? "";
    const res = await postFile(`/api/resume/parse?type=${encodeURIComponent(kind)}`, file);
    return ((await res.json()) as { text: string }).text;
  },

  profile: async (resume_text: string): Promise<Profile> =>
    (await post("/api/profile", { resume_text })).json(),

  rank: async (request: RankRequest): Promise<Shortlist> =>
    (await post("/api/rank", request)).json(),

  shortlistCsv: async (views: Job[]): Promise<Blob> =>
    (await post("/api/shortlist.csv", { views })).blob(),

  trackerMetrics: async (rows: Application[]): Promise<TrackerMetrics> =>
    (await post("/api/tracker/metrics", { rows })).json(),

  trackerCsv: async (rows: Application[]): Promise<Blob> =>
    (await post("/api/tracker.csv", { rows })).blob(),

  async importTracker(file: File): Promise<Application[]> {
    const res = await postFile("/api/tracker/import", file);
    return ((await res.json()) as { rows: Application[] }).rows;
  },
};

export function download(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}
