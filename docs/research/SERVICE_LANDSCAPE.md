# Service landscape

All pages accessed on 23 December 2026. "Search" means the figure comes from a
search result summarising third-party reviews, not from the vendor's own page.
Prices change; check the source before relying on them.

## 1A. Category

**Category:** job search triage. A tool that orders open listings for one
person and says why.

**User:** a student or early-career developer looking at remote technical jobs.
The sample personas and the senior-post filter point to this user.

**Job it does:** "I have more listings than evenings. Which ones do I apply to
first, and what is stopping me on the rest?"

**Data in:** one resume (PDF, DOCX or text), public listings from three boards,
a fixed skill list.

**Data out:** an ordered shortlist with three tiers, matched and missing skills,
the four parts of each score, a skill to learn next, an application tracker and
CSV files.

**What good looks like:** the order agrees with a human judge, every rank can be
checked by reading it, the same input gives the same output, the resume stays
where the user put it, and the listings are fresh and credited.

## 1B. Comparable products

"Cloud" means an account-based hosted service. Where a privacy model was not on
the page opened, it is marked `[VERIFY]`.

| Product | Target user | Core features | Price seen | Data and privacy | Interfaces | Open source | Limits seen | Learn / do not copy |
|---|---|---|---|---|---|---|---|---|
| [Teal](https://www.tealhq.com/pricing) | job seekers | tracker, resume builder, match score | free tier; Teal+ about $13/week, $29/month (search; the page returned 403) | cloud `[VERIFY]` | web, Chrome extension | no | match score mostly paid (search) | Learn: tracker next to matching. Do not copy: locking the reason behind a paywall |
| [Huntr](https://huntr.co/pricing) | job seekers | tracker, tailored resumes, autofill, matching | free up to 100 tracked jobs; Pro $40/month | cloud `[VERIFY]` | web, Chrome clipper | no | 2 tailored resumes free | Learn: CSV-like ownership of your list, clear free limits |
| [Simplify](https://simplify.jobs) | job seekers, students | job board, matching, autofill, tracker | core free; paid Simplify+ and Autopilot credits | cloud `[VERIFY]` | web, extension, iOS | no | autofill needs the extension | Learn: the user reviews and submits each form. Do not copy: auto-apply |
| [Jobscan](https://app.jobscan.co/plan) | job seekers | resume vs one job description scan | 5 free scans a month, $49.95/month (search) | cloud `[VERIFY]` | web | no | one job at a time | Learn: show which terms are missing |
| [Careerflow](https://careerflow.ai/premium) | job seekers | tracker, LinkedIn and resume tools | free limited; Premium $23.99/month (search) | cloud `[VERIFY]` | web, extension | no | free tracker capped (search) | Learn: statuses and follow-ups |
| [Jobright](https://jobright.ai) | job seekers | AI matching and agent | about $39.99/month (search) | cloud `[VERIFY]` | web | no | no public price page (search) | Do not copy: matching the user cannot inspect |
| [Sonara](https://www.sonara.ai) | job seekers | auto-apply | $23.95 per 4 weeks (search; site did not respond) | cloud `[VERIFY]` | web | no | shut down in 2024 and relaunched (search) | Do not copy: auto-apply; history lost if a service closes |
| [LazyApply](https://lazyapply.com/pricing) | high-volume applicants | auto-apply, referral emails | $99 to $999 a year | cloud; asks for a Gmail address | extension | no | no interview guarantee | Do not copy: bulk applying and automatic email |
| [Rezi](https://www.rezi.ai/pricing) | resume writers | resume builder, score, AI | free tier; $29/month | cloud `[VERIFY]` | web | no | resume focused | Not our job: resume writing |
| [Eztrackr](https://eztrackr.app) | job seekers | kanban tracker, skill match | free tracking, Pro tier | cloud `[VERIFY]` | web, extension | no | no export mentioned | Learn: keep CSV export |
| [Reactive Resume](https://rxresu.me) | job seekers | resume builder, ATS check, tracker | free | self-hostable; ATS check runs in the browser | web, Docker | MIT | no job feed | Learn: say plainly what leaves the machine |
| [Resume Matcher](https://github.com/srbhr/Resume-Matcher) | job seekers | tailor resume to a job, ATS score | free, own API key or local model | local first | web (Next.js + FastAPI), Docker, MCP | Apache-2.0 | one job at a time; tailoring needs an LLM | Learn: React front end over a Python API; scoring without an LLM |
| [JobSync](https://github.com/Gsync/jobsync) | self-hosters | tracker, AI match, board search | free | self-hosted | web, REST, MCP, extension | MIT | needs Postgres and a model | Learn: company job boards as a source. Do not copy: accounts and a database here |
| [Career-Ops](https://github.com/santifer/career-ops) | developers using AI CLIs | scoring, tailored CV, tracker, follow-ups | free; model costs | local; CV goes to the chosen model | CLI, terminal UI, experimental web | MIT | needs an AI CLI; weighting formula not published | Learn: never auto-submit. Ours differs by publishing the formula and needing no LLM |
| [AIHawk](https://github.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk) | volume applicants | search, score, auto-submit | free code, paid model key | local, sends to model provider | CLI and browser | MIT | macOS cannot submit | Do not copy: automated submission |
| [JobSpy](https://github.com/speedyapply/JobSpy) | developers | scrape LinkedIn, Indeed, others | free | local | Python, CLI, MCP | MIT | 429 blocks, proxies suggested | Do not copy: scraping sites that forbid it |
| [Indeed matching](https://indeed.com/news/releases/how-indeed-job-matching-works) | job seekers, employers | recommendations from profile and behaviour | free to seekers `[VERIFY]` | cloud, uses behaviour data | web, mobile `[VERIFY]` | no | the page does not say how a match is explained | Learn: screen clear non-matches before ranking |
| [Wellfound](https://wellfound.com) | startup job seekers | listings, profile, matches | free to candidates | cloud profile visible to recruiters | web | no | startups only | Not our job: hosting a profile |

### Gaps in the category

From the products above:

- Most hosted tools need an account and keep the resume on their servers.
- Scores are often a single number. Career-Ops and Resume Matcher show more,
  but none of the pages opened publish a full weighting formula with a fixed,
  repeatable ranking and no model API.
- None of the pages opened publish an accuracy measurement for their ranking.

This project's distinct points are those three: no account, a published
formula with per-job parts, and a measured (small) evaluation.

## 1C. APIs and services

| Service | Auth | Rate limit | Cost | Licence or terms | Privacy risk | Offline fallback | Test strategy | Decision |
|---|---|---|---|---|---|---|---|---|
| [Remotive API](https://github.com/remotive-com/remote-jobs-api) | none | blocked above 2/minute; advises at most 4 fetches a day | free | must link back and name Remotive; listings delayed 24 h; no re-posting to other job sites | none, no user data sent | snapshot | fixture JSON | VALID (in use). The 15-minute refresh is more often than advised |
| [Arbeitnow API](https://www.arbeitnow.com/blog/job-board-api) | none | not stated | free; page asks commercial users to propose a monthly fee | no other terms on the page | none | snapshot | fixture JSON | VALID for this student project; DEFER any paid use |
| [Jobicy API](https://github.com/Jobicy/remote-jobs-api) | none for public use | 30/s per IP; sync at most once an hour | free public; paid commercial | keep source and Jobicy URL | none | snapshot (has no Jobicy rows) | unit tests with stubbed responses | VALID (in use). Refresh should be hourly or slower |
| [Adzuna](https://developer.adzuna.com/docs/terms_of_service) | API key | per plan | free for evaluation, paid plans | attribution logo; licence for many uses | key handling | none | fixtures | DEFER: adds a key, which breaks "no API key" |
| [Greenhouse job board](https://docs.greenhouse.io/job-board.html) | none for GET | unspecified | free | per company board | none | snapshot | fixtures | DEFER: needs a company list to query |
| [Lever postings](https://github.com/lever/postings-api) | none shown for reading | stated for POST only | free | meant for building job sites | none | snapshot | fixtures | DEFER: same reason |
| [Ashby postings](https://developers.ashbyhq.com/docs/public-job-posting-api) | none shown | not stated | free | for a company's own careers page | none | snapshot | fixtures | DEFER: same reason |
| [Himalayas](https://himalayas.app/api) | none, optional key | 60/minute with key | free | visible attribution; no forwarding to other boards | none | snapshot | fixtures | DEFER: a good fourth source, but new sources change rankings and need evaluation first |
| [Remote OK](https://remoteok.com/api) | none | not stated | free | follow link and credit required | none | snapshot | fixtures | DEFER: same reason |
| LinkedIn | n/a | n/a | n/a | [prohibits scraping and automation](https://www.linkedin.com/help/linkedin/answer/a1341387) | account loss | n/a | n/a | REJECT |
| [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | none | one download | free | Apache-2.0; input cut at 256 word pieces | none, runs locally | cached files | tests skip without cache; CI caches it | VALID (in use) |
| [ESCO skills API](https://esco.ec.europa.eu/en/use-esco/use-esco-services-api) | `[VERIFY]` | `[VERIFY]` | `[VERIFY]` | EUPL 1.2 for the API software | none | local API download | n/a | DEFER: could widen the 100-skill list; needs a new evaluation |
| Hosted LLM APIs | key | per plan | paid | provider terms | resume leaves the machine | none | n/a | REJECT: breaks determinism and privacy claims |
| [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) | account | free tier | free | reads the first dependency file it finds, entrypoint folder first, then root | resume is processed on their server | n/a | existing UI tests | VALID (in use). Root `requirements.txt` must stay as it is |
