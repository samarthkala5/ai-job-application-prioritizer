# Use-case decisions

Eight yes or no questions per candidate:

1. Fits the repo's purpose
2. Solves a real user need
3. Testable
4. Measurable
5. Respects licences and terms
6. Does not duplicate the Python core
7. Maintainable by this team
8. Improves UX or a metric

| Candidate | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | Decision |
|---|---|---|---|---|---|---|---|---|---|
| React UI | yes | yes | yes | yes | yes | yes | yes | yes, modestly | VALID |
| TypeScript shared types | yes | no (developer need) | yes | yes | yes | yes | yes | no | VALID, small |
| Node BFF | partly | no | yes | yes | yes | yes | yes | no | VALID because requested; weak |
| FastAPI adapter | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| Electron | no | no | yes | no | yes | yes | no | no | REJECT |
| Swift (iOS) client | no | no | yes | no | yes | yes | no | no | REJECT |
| Kotlin (Android) client | no | no | yes | no | yes | yes | no | no | REJECT |
| Linux target (Docker, script, CI) | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| Explainability in React | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| History | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| Tracker and CSV | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| Offline indicator | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| Health checks | yes | yes | yes | yes | yes | yes | yes | yes | VALID |
| Alerts | yes | partly | yes | yes | yes | yes | no | yes | DEFER |
| New job sources | yes | yes | yes | yes | yes, per source | yes | yes | unknown until evaluated | DEFER |
| Auto-apply | no | no | no | no | no | yes | no | no | REJECT |
| LLM tailoring in the app | partly | yes | no | no | yes | yes | no | unknown | REJECT |
| Accounts and database | no | partly | yes | yes | yes | yes | no | no | REJECT |
| Scraping LinkedIn or Indeed | partly | yes | no | yes | no | yes | no | yes | REJECT |

## Rationale

**React UI: VALID.** Streamlit reruns the script on every interaction and the
current app builds much of its page from HTML strings. React gives real
components, keyboard-friendly rows and testable screens. The gain is modest:
the Streamlit app already works and is deployed. React therefore sits behind a
flag, and Streamlit stays the default.

**TypeScript shared types: VALID, small.** One package describes the payloads
that the API returns so the BFF and the web app agree. It has no runtime code.
It serves developers, not users. It can drift from Python, so a contract test
compares real API responses with the field lists.

**Node BFF: VALID only because the migration asks for it.** Its real duties are
narrow: serve the built React files, check input and upload size before Python
sees it, and give one health answer for both processes. FastAPI could do all of
this alone. Removing the BFF later means serving `frontend-react/dist` from
FastAPI. This is the weakest part of the design and it adds a second runtime.

**FastAPI adapter: VALID.** The repo had no HTTP API, so a React UI could not
reach the Python core. The adapter parses the request, calls the same functions
the CLI and Streamlit app call, and returns JSON. No ranking code lives in it.

**Electron: REJECT.** The product is a web page and a CLI. A desktop shell would
ship Chromium, Node, Python and PyTorch to show one page that already runs on
localhost.

**Swift and Kotlin clients: REJECT.** Results are computed for one uploaded
resume and kept in one session. There is nothing stored for a phone to read,
and a phone cannot run the Python core.

**Linux target: VALID.** A container, a run script and an Ubuntu CI job let
anyone run the same thing that was tested.

**Explainability, history, tracker, CSV, offline indicator: VALID.** They exist
in Streamlit, users can see them, and each can be compared with the Python
output.

**Health checks: VALID.** A container needs one. It costs one route per process.

**Alerts: DEFER.** They need stored history and a scheduler. The web app keeps
neither. The Pro agent skill already reports what changed since the last run.

**New job sources: DEFER.** Each one changes what gets ranked. The evaluation
set would need new labels before any claim about quality.

**Auto-apply: REJECT.** The product helps a person choose. Submitting for them
breaks site terms and lowers application quality.

**LLM tailoring in the app: REJECT.** It would send the resume to a third party
and end "same input, same output".

**Accounts and database: REJECT.** They would store resumes and job history,
which the app promises not to do.

**Scraping LinkedIn or Indeed: REJECT.** LinkedIn's terms forbid it, and
scrapers break often.
