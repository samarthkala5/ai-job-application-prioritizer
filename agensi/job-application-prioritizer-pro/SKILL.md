---
name: job-application-prioritizer-pro
description: Ranks today's live remote job listings against the user's resume and sorts them into three tiers (apply now, learn one skill first, leave for later), with matched skills, missing skills, rough effort per gap and a search link to learn each missing skill. Remembers earlier runs to show only what is new, tailors resume bullets and a cover note to each top job from the resume's own facts, tracks applications with follow-up dates, and plans the next skill. Runs on the user's machine and gives the same answer for the same input, using TF-IDF screening, SBERT meaning match and skill overlap. No API keys, no LLM calls, and the resume never leaves the machine. Use when the user asks which jobs to apply to, wants to match or rank jobs against a resume or CV, wants this week's new matches, wants a resume tailored to a job, wants to log or follow up on applications, or asks what skill to learn next.
version: 1.2.0
---

# Job Application Prioritizer Pro

This skill ships five small Python scripts. You run them on the user's machine to rank remote job listings for one resume, remember what the user has already seen and applied to, and turn the result into a short, honest plan.

- `scripts/fetch_jobs.py` downloads today's listings from three public job boards (Arbeitnow, Remotive, Jobicy). Network only. It never opens a local file.
- `scripts/screen_jobs.py` reads the resume and the listings, drops duplicates, senior-only, non-English and non-technical posts, and keeps the 100 closest by TF-IDF. Local only.
- `scripts/rank_jobs.py` scores the survivors with a local SBERT model and skill overlap, and assigns tiers. Local only.
- `scripts/track_jobs.py` keeps `tracker.json`: which jobs earlier runs showed (so it can report only what changed) and the user's applications with follow-up dates. Local only, standard library.
- `scripts/tailor_brief.py` lists, for each top job, the resume lines that prove each matched skill, the job's own sentences that ask for them, and the skills that must not be claimed. You write the tailored bullets from it. Local only, standard library.

## When to use

- "Which of these jobs should I apply to first?"
- "Match my resume to jobs" / "rank jobs for my CV"
- "What skill should I learn to get more interviews?"
- "Find remote jobs that fit my resume"
- "Anything new this week?" / "run my job check"
- "Tailor my resume for the top job" / "write a cover note for job 2"
- "I applied to job 3" / "which applications need a follow-up?"

Do not use it to write a resume from scratch, to apply to jobs or send messages for the user, or for non-English listings.

## Step 1: Get the resume

Ask for the resume path if the user has not given one. Accepted formats: `.pdf`, `.docx`, `.txt`, `.md`. If they paste resume text into the chat, save it to a `.txt` file and use that path. A scanned PDF has no text layer; ask for a text version.

Do not upload, paste or send the resume anywhere. Only `screen_jobs.py` and `rank_jobs.py` read it, and neither makes a network call.

## Step 2: Set up (first run only)

The working folder is `~/.job-prioritizer`. If `~/.job-prioritizer/.venv` and the five scripts already exist there, skip to Step 3. After the skill updates, copy the scripts again (Step 2.1) so the folder has the current versions; `tracker.json` is the user's data and is never overwritten.

Tell the user what you are about to install: about 1 to 1.5 GB on disk, mostly PyTorch, plus a 90 MB model. Python 3.11 or newer is required (`python3 --version`). Then:

1. Create `~/.job-prioritizer` and copy the five files from this skill's `scripts/` folder into it, unchanged.
2. Create the environment and install pinned public packages:

```bash
cd ~/.job-prioritizer
python3 -m venv .venv
.venv/bin/pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install numpy==2.4.6 scikit-learn==1.9.1 sentence-transformers==6.3.0 PyMuPDF==2.2 python-docx==1.2.0
```

3. Download the SBERT model once:

```bash
.venv/bin/python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"
```

On Windows use `.venv\Scripts\pip` and `.venv\Scripts\python`. On macOS and Windows a plain `pip install torch==2.15.0` also works; the CPU index keeps Linux from pulling several GB of GPU libraries.

## Step 3: Run the ranking

```bash
cd ~/.job-prioritizer
.venv/bin/python track_jobs.py list --due
.venv/bin/python fetch_jobs.py --out jobs.json
.venv/bin/python screen_jobs.py --resume "/path/to/resume.pdf" --jobs jobs.json --out screened.json
.venv/bin/python rank_jobs.py --jobs screened.json --json --top 12 > ranked.json
.venv/bin/python track_jobs.py --json diff --report ranked.json
```

- `track_jobs.py list --due` first: if any follow-up is due, it goes at the top of your report.
- Progress goes to stderr; `ranked.json` is pure JSON. Read it for Step 4.
- `diff` compares this shortlist with the last run and then remembers it. Its JSON has `first_run`, `last_run`, `new`, `moved_up`, `moved_down`, `unchanged` and `dropped_off`. Each job carries `status` if the user already tracked it.
- `fetch_jobs.py` exits 3 only if every board failed. If one board fails, the others still count. If the user already has a `jobs.json` from today, reuse it.
- `screen_jobs.py` exits 2 if the resume cannot be read: show the error line and ask for another file.
- `rank_jobs.py` exits 4 if the model is not cached: run the download in Step 2.3 again. Exit 3 means nothing made the shortlist.
- `screened.json` holds the resume text so the ranker and `tailor_brief.py` can read it. It stays in `~/.job-prioritizer`. Offer to delete `jobs.json`, `screened.json` and `ranked.json` when the session is over. Never delete `tracker.json` unless the user asks: it is their history.

## Step 4: Read the JSON

- `stats`: `scanned`, `passed_screening`, `shortlisted`, `tier_counts`.
- `jobs[]`: in display order (Tier 1 first, then by score). Each has `tier`, `tier_label`, `title`, `company`, `url`, `score`, `parts` (`skill_overlap`, `semantic`, `experience`, `title_match`), `matched_skills`, `missing_skills[]` (`skill` plus a `learn` search link) and `effort_chance[]` (`effort_weeks`, `demand`, `verdict`).
- `best_skills_to_learn[]`: missing skills ranked by how many shortlisted jobs would move up a tier (`moves_up_a_tier`), then how many ask for them (`jobs_asking`), each with a `learn` link.
- `feed`: when the listings were fetched, and a `warning` naming any board that returned nothing.

Tier rules, if the user asks: Tier 1 = skill overlap above 0.70, experience fits, and at least three named skills. Tier 3 = overlap below 0.40. Everything else is Tier 2. Score = 0.40 skill overlap + 0.30 meaning (SBERT) + 0.20 experience + 0.10 title match.

## Step 5: Report to the user

Keep it short and in this order:

0. Follow-ups due (from `list --due`), if any: company, title, and how many days since they applied.
1. One line: how many listings were scanned, how many passed screening, how many made the shortlist. On a repeat run, add what changed since `last_run`: new jobs, jobs that moved up, jobs that dropped off. Lead with the new ones; do not repeat jobs the user already applied to as if they were news.
2. **Apply now (Tier 1):** each job as title, company, link, plus one line on why (matched skills).
3. **Learn one skill first (Tier 2):** each job with its missing skills.
4. **Later (Tier 3):** titles only, unless the user asks for more.
5. **Best skill to learn next:** the top entry of `best_skills_to_learn`, with its rough weeks, how many jobs it would move up, and its `learn` link.
6. A plan for this week: apply to Tier 1 first, start the one skill, follow up in a week.
7. Offer the next steps in one line: tailor the resume for a Tier 1 job, log an application, or plan the skill.

Rules:

- Never call a score a chance of getting hired. Scores rank jobs for this resume only.
- Effort weeks and demand are hand-set estimates. Say "about" and "rough".
- Never invent a job, company, link or skill that is not in the JSON.
- Never mark a job applied unless the user says they applied.
- If the shortlist is empty, say so plainly and suggest adding a skills section that names specific tools (Python, React, SQL and so on), then run the last two commands of Step 3 again.

## Step 6: Tailor the resume for a top job (when asked, or offered and accepted)

```bash
cd ~/.job-prioritizer
.venv/bin/python tailor_brief.py --screened screened.json --report ranked.json --json
.venv/bin/python tailor_brief.py --screened screened.json --report ranked.json --json --job 4
```

With no `--job` it covers every Tier 1 job; `--job N` (repeatable) picks ranks. Exit 3 means no Tier 1 job; ask which rank to use. For each job in the brief, write:

1. **3 to 5 resume bullets.** Start from a line in `resume_evidence` and rephrase it toward the wording in `job_asks`. Keep every number, tool and employer exactly as the resume has it. Put the job's most-asked matched skill first.
2. **A cover note of at most 120 words**: one line on why this role, two lines of proof drawn from the same evidence, one line on the gap (a skill from `do_not_claim` the user is learning, only if they confirm they are), and a closing line.

Hard rules, no exceptions:

- Only facts in `resume_evidence` may appear. No new tools, numbers, titles, employers or dates.
- Never claim a skill in `do_not_claim`.
- A skill in `listed_only` stays in the skills section; do not invent a bullet to prove it.
- Show the bullets as suggestions for the user to paste. Do not edit their resume file unless they ask you to.

## Step 7: Track applications

```bash
cd ~/.job-prioritizer
.venv/bin/python track_jobs.py set --report ranked.json --job 3 --status applied
.venv/bin/python track_jobs.py set --job "https://job-url" --status interview --note "Call Tuesday 3pm"
.venv/bin/python track_jobs.py list
.venv/bin/python track_jobs.py export --csv applications.csv
```

- Statuses: `saved`, `applied`, `interview`, `offer`, `rejected`, `closed`.
- `applied` sets a follow-up 7 days out; `--follow-up YYYY-MM-DD` changes it. `rejected`, `offer` and `closed` clear it.
- `--job` takes a rank from the current `ranked.json` or the job URL. Confirm the job title back to the user after each change.

## Step 8: Plan the next skill (when asked)

Take the top entry of `best_skills_to_learn` (or the skill the user names) and write a two-week plan:

- Week 1: the basics, 30 to 60 minutes a day, starting from the `learn` link.
- Week 2: one small project that uses the skill the way the shortlisted jobs describe it (quote one `job_asks`-style line from a job that asks for it).
- The resume line to add once the project is done, written as a plan, not as a claim.

Use "about" for the weeks: the estimates are rough.

## Weekly re-runs

The skill is built to be run again. When the user comes back ("anything new?", "run my job check"), do Step 3 with the same resume path and report only what changed, plus due follow-ups. If the user wants it on a schedule and your agent supports scheduled tasks, offer to set up a weekly run; create it only after they say yes.
