# Feature matrix

"Seen in" names products from [SERVICE_LANDSCAPE.md](SERVICE_LANDSCAPE.md).
Complexity and value are this team's judgement, not measurements.
"Has it" means the repo already had it before the migration.

| Feature | Seen in products | User value | Complexity | Fit with repo | Testable | Privacy or ToS risk | Decision |
|---|---|---|---|---|---|---|---|
| Ranked shortlist with tiers | Jobright, Career-Ops | high | has it | core | yes | none | VALID, keep |
| Explainability: matched, missing, score parts | Jobscan, Resume Matcher (partly) | high | has it | core | yes | none | VALID, port to React |
| Profile confirm before ranking | Rezi, Teal `[VERIFY]` | high | has it | core | yes | none | VALID, port |
| Skill to learn next | none of the pages opened | medium | has it | good | yes | estimates are hand set | VALID, port with the label |
| Session history | none of the pages opened | medium | has it | good | yes | session only | VALID, port |
| Application tracker | Teal, Huntr, Simplify, Eztrackr, JobSync | high | has it | good | yes | session only | VALID, port |
| CSV export and import | Eztrackr imports only | medium | has it | good | yes | spreadsheet formula injection from job titles | VALID, port; risk recorded |
| Offline mode | Reactive Resume (self-host) | high for demos | has it | good | yes | none | VALID, add an indicator |
| Alerts and follow-up reminders | Career-Ops, Huntr | medium | high (needs a scheduler and storage) | weak in a stateless web app; the Pro agent skill already does it | yes | stores history | DEFER |
| Health checks | self-hosted apps | medium | low | good for a container | yes | none | VALID |
| CLI with JSON | Career-Ops, JobSpy | high for scripts | has it | good | yes | none | VALID, keep |
| HTTP API | Resume Matcher, JobSync | medium | low | needed by any non-Python UI | yes | resume in request body; bind to localhost | VALID, thin adapter |
| Desktop app | Resume Matcher via Docker only | low | medium | none | yes | none | REJECT |
| Native mobile read-only | Simplify has iOS | low: results live in one session | high | none | hard | none | REJECT |
| Accounts and database | Teal, Huntr, JobSync | low here | high | breaks "no account" | yes | stores personal data | REJECT |
| Auto-apply | LazyApply, Sonara, AIHawk | debatable | high | breaks the purpose | hard | site terms, spam | REJECT |
| LLM resume tailoring | Resume Matcher, Rezi | medium | medium | the Pro agent skill lets the user's own agent do it | hard | resume sent out | REJECT in the web app |
| Scraping LinkedIn or Indeed | JobSpy | more listings | medium | no | fragile | terms forbid it | REJECT |
| More official job sources | JobSync | medium | low per adapter | good | yes | terms per source | DEFER until evaluated |
| Docs | all open source | high | low | good | partly | none | VALID |
| Tests and CI | open source | high | low | has it | yes | none | VALID, extend |
| Browser tracker persistence (localStorage) | hosted tools persist | medium | low | changes the privacy statement | yes | leaves data on a shared machine | DEFER, owner decision |
