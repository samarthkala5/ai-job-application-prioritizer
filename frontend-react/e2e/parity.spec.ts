/* React, BFF and Python together, offline, against the real Streamlit wizard. */
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { percent, twoDecimals } from "../src/format";
import { python } from "../playwright.config";

type View = [title: string, tier: number, overlap: number, score: number, missing: number];

function streamlit(sample: string): { views: View[]; other: string[] } {
  const out = execFileSync(python, [path.join(import.meta.dirname, "streamlit_expected.py"), sample], {
    encoding: "utf-8",
    env: { ...process.env, HF_HUB_OFFLINE: "1" },
    stdio: ["ignore", "pipe", "ignore"],
  });
  const line = out.split("\n").find((l) => l.startsWith("EXPECTED "));
  return JSON.parse(line!.slice("EXPECTED ".length));
}

async function rank(page: Page, sample: string) {
  await page.goto("/");
  await page.getByLabel("Or try a sample resume").selectOption(sample);
  await page.getByRole("button", { name: "Analyze My Fit" }).click();
  await page.getByRole("button", { name: "Rank my jobs" }).click();
  await expect(page.getByRole("heading", { name: "Your Shortlist" })).toBeVisible();
}

for (const sample of ["Software developer", "ML engineer", "Embedded"]) {
  test(`same order, tiers and scores as Streamlit: ${sample}`, async ({ page, request }) => {
    const meta = await (await request.get("/api/meta")).json();
    const key = Object.keys(meta.samples).find((k) => k.startsWith(sample))!;
    const expected = streamlit(key);
    expect(expected.views.length).toBeGreaterThan(0);

    await rank(page, key);
    const rows = page.getByTestId("ranked-job");
    await expect(rows).toHaveCount(expected.views.length);
    const shown = await rows.locator("summary").evaluateAll((items) =>
      items.map((s) => [
        s.querySelector(".title")!.firstChild!.textContent,
        s.querySelector(".tier")!.textContent,
        s.querySelector(".match")!.textContent,
        s.querySelector(".score")!.textContent,
        s.querySelector(".missing")!.textContent,
      ]),
    );
    expect(shown).toEqual(
      expected.views.map(([title, tier, overlap, score, missing]) => [
        title,
        `Tier ${tier}`,
        `${percent(overlap)}% skills`,
        `score ${twoDecimals(score)}`,
        `${missing} missing`,
      ]),
    );
    const others = page.locator("ul.others strong");
    await expect(others).toHaveText(expected.other);
  });
}

test("offline badge, why panel, PDF upload, tracker and CSV, no outside requests", async ({
  page,
}) => {
  const outside: string[] = [];
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.protocol !== "blob:" && url.hostname !== "127.0.0.1") outside.push(r.url());
  });

  await page.goto("/");
  await expect(page.getByText(/Offline mode: 100 listings/)).toBeVisible();

  await page.getByLabel("Upload a PDF or DOCX").setInputFiles({
    name: "resume.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("not a pdf"),
  });
  await expect(page.getByRole("alert")).toContainText("couldn't read that file");

  await rank(page, "ML engineer");
  const first = page.getByTestId("ranked-job").first();
  await first.locator("summary").click();
  await expect(first.getByText("Score breakdown")).toBeVisible();
  await expect(first.getByText(/Open the listing on (Arbeitnow|Remotive|Jobicy)/)).toBeVisible();

  const csv = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download shortlist (CSV)" }).click();
  const shortlistCsv = readFileSync((await (await csv).path())!, "utf-8");
  expect(shortlistCsv.split("\n")[0]).toContain("rank,job_title,company,tier");

  await first.getByRole("button", { name: /^Track / }).click();
  await page.getByLabel("Status, row 1").selectOption("Applied");
  await expect(page.getByTestId("sent")).toHaveText("1");

  const exported = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  const trackerFile = (await (await exported).path())!;
  await page.getByLabel("Import a saved tracker (CSV)").setInputFiles({
    name: "tracker.csv",
    mimeType: "text/csv",
    buffer: readFileSync(trackerFile),
  });
  await expect(page.getByTestId("tracked")).toHaveText("2");

  expect(outside).toEqual([]);

  if (process.env.SCREENSHOT) {
    await page.setViewportSize({ width: 1200, height: 900 });
    await page.getByRole("heading", { name: "Your Shortlist" }).scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.resolve(import.meta.dirname, "../../docs/screenshots/react_dashboard.png") });
  }
});
