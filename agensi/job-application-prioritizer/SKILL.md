---
name: job-application-prioritizer
description: Ranks today's live remote job listings against the user's resume and sorts them into three tiers (apply now, learn one skill first, leave for later), with matched skills, missing skills, effort-vs-chance per gap and a link to learn each missing skill. Runs locally and deterministically with TF-IDF, SBERT and skill-overlap fusion; no API keys, no LLM calls, the resume never leaves the machine. Use when the user asks which jobs to apply to, wants to match or rank jobs against a resume or CV, asks what skill to learn next for their job search, or wants a prioritized job shortlist.
version: 1.0.0
---

# Job Application Prioritizer

You run an open-source Python tool on the user's machine. It ranks remote job listings for one resume and explains every rank. Your job is to set it up once, run it, and turn its JSON into a short, honest plan for the user.

Source: https://github.com/samarthkala5/ai-job-application-prioritizer

## When to use

- "Which of these jobs should I apply to first?"
- "Match my resume to jobs" / "rank jobs for my CV"
- "What skill should I learn to get more interviews?"
- "Find remote jobs that fit my resume"

Do not use it to write or rewrite a resume, to apply to jobs for the user, or for non-English listings.

## Step 1: Get the resume

Ask for the resume path if the user has not given one. Accepted formats: `.pdf`, `.docx`, `.txt`, `.md`. If they paste resume text into the chat, save it to a temporary `.txt` file and use that path. A scanned PDF has no text layer; ask for a text version in that case.

Do not upload, paste or send the resume anywhere. The tool reads it locally.

## Step 2: Set up the tool (first run only)

Check for an existing copy first: `~/ai-job-application-prioritizer/scripts/prioritize.py`. If it exists, skip to Step 3.

Otherwise, tell the user what you are about to install (about 1 to 1.5 GB on disk, mostly PyTorch; the SBERT model adds about 90 MB on first run), then run:

```bash
git clone --depth 1 --branch v1.0.0 https://github.com/samarthkala5/ai-job-application-prioritizer.git ~/ai-job-application-prioritizer
cd ~/ai-job-application-prioritizer
python3 -m venv .venv
.venv/bin/pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt
```

On Windows use `.venv\Scripts\pip` and `.venv\Scripts\python`. Python 3.11 or newer is required; check with `python3 --version`. If the `v1.0.0` tag is missing, clone without `--branch`.

## Step 3: Rank

```bash
cd ~/ai-job-application-prioritizer
.venv/bin/python scripts/prioritize.py --resume "/path/to/resume.pdf" --json --top 12
```

- The first run loads the model and takes about 20 seconds. Later runs are faster.
- Add `--offline` to rank the bundled snapshot instead of live listings (no network). Use it if the user is offline or asks for it.
- stdout is pure JSON. Progress messages go to stderr; ignore them.
- Exit code 2 means the resume could not be read: show the error line and ask for another file. Exit code 3 means no listings were available: retry once with `--offline`.

## Step 4: Read the JSON

- `stats`: `scanned`, `passed_screening`, `shortlisted`, `tier_counts`.
- `jobs[]`: in display order (Tier 1 first, then by score). Each has `tier`, `tier_label`, `title`, `company`, `url`, `score`, `parts` (`skill_overlap`, `semantic`, `experience`, `title_match`), `matched_skills`, `missing_skills[]` (`skill` + `learn` link) and `effort_chance[]` (`effort_weeks`, `demand`, `verdict`).
- `best_skills_to_learn[]`: missing skills ranked by how many shortlisted jobs ask for them (`jobs_asking`) and how many would move up a tier (`moves_up_a_tier`), each with a `learn` link.
- `feed`: `source` is `live` or `snapshot`. If `warning` is set, tell the user the listings may be stale.

Tier rules, in case the user asks: Tier 1 = skill overlap above 0.70, experience fits, and at least three named skills. Tier 3 = overlap below 0.40. Everything else is Tier 2. Score = 0.40 skill overlap + 0.30 meaning (SBERT) + 0.20 experience + 0.10 title match.

## Step 5: Report to the user

Keep it short and in this order:

1. One line: how many listings were scanned, how many passed screening, how many made the shortlist.
2. **Apply now (Tier 1):** each job as `title, company, link`, plus one line on why (matched skills).
3. **Learn one skill first (Tier 2):** each job with its missing skills.
4. **Later (Tier 3):** titles only, unless the user asks for more.
5. **Best skill to learn next:** the top entry of `best_skills_to_learn`, with its rough weeks, how many jobs it would move up, and its `learn` link.
6. A plan for this week: apply to Tier 1 jobs first, start the one skill, follow up in a week.

Rules:

- Never call a score a chance of getting hired. Scores rank jobs for this resume only.
- Effort weeks and demand are hand-set estimates. Say "about" and "rough".
- Never invent a job, company, link or skill that is not in the JSON.
- If the shortlist is empty, say so plainly and suggest adding a skills section that names specific tools (Python, React, SQL and so on), then run again.

## Optional: the visual dashboard

If the user wants the full interface (wizard, categories, tracker, history):

```bash
cd ~/ai-job-application-prioritizer
.venv/bin/streamlit run frontend/app.py
```

Then point them to http://localhost:8501.
