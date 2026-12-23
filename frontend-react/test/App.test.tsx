import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App, FeedBadge } from "../src/App";
import { feed, meta, profile, shortlist } from "./fixtures";

const sent: { url: string; body: unknown }[] = [];
let failRank = false;

const reply = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });

beforeEach(() => {
  sent.length = 0;
  failRank = false;
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body;
    sent.push({ url, body });
    if (url === "/api/meta") return reply(meta);
    if (url === "/api/profile") return reply(profile);
    if (url === "/api/rank")
      return failRank ? reply({ error: "Something went wrong." }, 500) : reply(shortlist);
    if (url.startsWith("/api/resume/parse")) return reply({ text: "Parsed resume text" });
    if (url === "/api/tracker/metrics") {
      const rows = (body as { rows: unknown[] }).rows;
      return reply({ tracked: rows.length, counts: {}, sent: 0, reply_rate: null, due: 0 });
    }
    return reply({ error: "unexpected" }, 404);
  });
});

afterEach(() => vi.unstubAllGlobals());

async function toResults() {
  const user = userEvent.setup();
  render(<App />);
  await user.selectOptions(
    await screen.findByLabelText("Or try a sample resume"),
    "Software developer",
  );
  await user.click(screen.getByRole("button", { name: "Analyze My Fit" }));
  await user.click(await screen.findByRole("button", { name: "Rank my jobs" }));
  return user;
}

it("shows the offline indicator", async () => {
  render(<App />);
  expect(await screen.findByText(/Offline mode: 2 listings/)).toBeTruthy();
});

it("says when the boards failed without offline mode", () => {
  render(<FeedBadge meta={{ ...meta, offline: false }} shortlist={null} />);
  expect(screen.getByRole("status").textContent).toBe(feed.warning);
});

it("sends the confirmed choices and keeps the server's order", async () => {
  await toResults();
  const jobs = await screen.findAllByTestId("ranked-job");
  expect(jobs.map((j) => j.querySelector(".title")?.firstChild?.textContent)).toEqual([
    "Backend Engineer",
    "Data Engineer",
  ]);
  expect(sent.find((s) => s.url === "/api/rank")?.body).toEqual({
    resume_text: meta.samples["Software developer"],
    title: "Software Developer",
    add_skills: [],
    lanes: ["software"],
    job_type: "Any type",
    region: "Anywhere",
  });
});

it("explains a rank and never links a non-web URL", async () => {
  await toResults();
  const [first, second] = await screen.findAllByTestId("ranked-job");
  const why = within(first!);
  expect(why.getByText("Skill overlap, weight 0.40")).toBeTruthy();
  expect(why.getByText("62% skills")).toBeTruthy(); // Python rounds 62.5 to 62
  expect(why.getByText("Open the listing on Remotive")).toBeTruthy();
  expect(within(second!).queryByText("Open the listing on Remotive")).toBeNull();
});

it("tracks a job once and lists the run in history", async () => {
  const user = await toResults();
  const track = await screen.findByRole("button", { name: "Track Backend Engineer" });
  await user.click(track);
  await user.click(track);
  expect((screen.getByLabelText("Job, row 1") as HTMLInputElement).value).toBe("Backend Engineer");
  expect(screen.queryByLabelText("Job, row 2")).toBeNull();
  expect(screen.getByText("Recent analyses")).toBeTruthy();
});

it("reopens a past run after starting over, without a dead button", async () => {
  const user = await toResults();
  await user.click(await screen.findByRole("button", { name: "New resume" }));
  await user.click(screen.getByRole("button", { name: "Open this shortlist" }));
  expect(screen.getByText(/Ranked for the Software developer sample/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Change lanes" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Analyze My Fit" })).toBeNull();
});

it("keeps the choices when changing lanes", async () => {
  const user = await toResults();
  await user.click(await screen.findByRole("button", { name: "Change lanes" }));
  await user.selectOptions(screen.getByLabelText("Region"), "Europe");
  await user.click(screen.getByRole("button", { name: "Rank my jobs" }));
  await user.click(await screen.findByRole("button", { name: "Change lanes" }));
  expect((screen.getByLabelText("Region") as HTMLSelectElement).value).toBe("Europe");
});

it("shows the server's message when ranking fails", async () => {
  failRank = true;
  await toResults();
  expect((await screen.findByRole("alert")).textContent).toBe("Something went wrong.");
});

it("parses an upload and sends the type, not the file name", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.upload(
    await screen.findByLabelText("Upload a PDF or DOCX"),
    new File(["%PDF"], "My Name Resume.pdf", { type: "application/pdf" }),
  );
  expect((await screen.findByDisplayValue("Parsed resume text")).tagName).toBe("TEXTAREA");
  expect(sent.at(-1)?.url).toBe("/api/resume/parse?type=pdf");
});
