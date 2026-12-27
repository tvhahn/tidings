# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Versioning

This project follows [Semantic Versioning](https://semver.org/).

- **MAJOR** — breaking API changes, incompatible database schema changes, or removal of a supported bank parser.
- **MINOR** — new features, new bank parsers, new notification providers.
- **PATCH** — bug fixes, parser updates for bank email template changes, documentation.

**Pre-1.0 (`0.x`) versions may contain breaking changes between minor releases.** Read the changelog before upgrading. A 1.0 release will mark API and schema stability.

## [Unreleased]

### Added

- Build the Lambda container image in AWS CodeBuild instead of on a local Docker daemon: `docker/email_parsing/12_create_codebuild_project.sh` creates the project once and `13_codebuild_build_and_push.sh` builds a pushed commit and pushes `:latest` plus a `git-<sha>` tag to ECR (about a minute and half a cent per build, inside the free tier). The local-Docker scripts 0/2/3 still work.
- Keep the agent CLIs through image updates: a derived Dockerfile
  (`docker/ai_clis/Dockerfile`) layers the Claude Code, Codex, and Gemini CLIs
  onto the published image under a local tag, so hosts that auto-pull a moving
  tag no longer lose the CLI providers on the next update. The
  `INSTALL_AI_CLIS` full-rebuild path is unchanged; the override example
  explains when each applies. Local builds also stop uploading `node_modules`
  and `.env` files into the Docker build context.
- Install as an app: the self-hosted dashboard now ships a web app manifest and
  home-screen icons, so browsers offer install / add to home screen when the
  instance is served over HTTPS. The marketing landing and demo surfaces are
  deliberately not installable and are unchanged.
- Stay passwordless: a switch in Settings → Password (and a matching action on
  the banner itself) hides the "No password set" reminder for instances that
  run without a password on purpose. Auth behavior is unchanged; setting a
  password later retires the switch.
- AWS variant: the ingestion Lambda takes its categorization model and
  reasoning effort from optional environment variables (`CATEGORIZATION_MODEL`,
  `CATEGORIZATION_REASONING_EFFORT`) instead of a value baked into the image,
  so changing models no longer needs a rebuild. Two more variables carry
  personal settings to installs that have no `data/` directory:
  `NOTIFICATION_BLOCKED_COMPANIES` (merchants that should not send an alert)
  and `USER_MAPPINGS` (your forwarding addresses). They work on any install. A
  new script sets them without disturbing the function's other variables; see
  the [AWS deployment guide](docs/guides/aws-deployment.md).

### Changed

- The Journal and Budgets open with a quieter first screen. The Journal leads
  with what you have spent, one sentence on where the month is heading, and a
  plain bar toward the ceiling, beside two figures: room below the ceiling and
  regular charges still expected. On wide screens these sit in a column next to
  the days, with the charges still to come listed by date. The
  month-over-month figure, the pace bar's marks, and per-day transaction counts
  are gone. Budgets opens the same way, then shows a tile per category group
  before the full table. The sidebar keeps only the six-month chart, now drawn
  against the ceiling with the current month's projection behind it.

- The `:main` container images now publish only after the commit passes CI.
  Previously every push to trunk published immediately, tests or not; if you
  track `:main`, a red build no longer reaches you. Release tags (`:latest`,
  `:vX.Y.Z`) are unchanged.
- Marketing landing: the closing olive-tree photograph now reaches up to the
  FAQ's last question and stays put when an answer opens (the text slides over
  the scene instead of pushing it), the demo subtitle says the demo runs in
  your browser, and the footer theme control is a quiet three-icon row. The
  social-share card is now an illustrated scene — an olive sapling and a
  notebook in morning light — instead of a text-only card.
- The default OpenAI model is now `gpt-5.6-luna` (was `gpt-5.4-nano`) for every
  feature on the OpenAI API provider with no model picked. Replaying real
  transactions, it matched human-assigned categories more often and gave the
  same answer more consistently. It costs about four times as much per call,
  which is still under a cent a month at single-user volume; pick
  `gpt-5.4-nano` in Settings → AI routing to keep the previous model.
- OpenAI requests now use the Responses API with storage turned off, so
  transaction details, email text, and receipt images are not retained on
  OpenAI's side. No configuration change is needed.
- AWS variant: new `email-parser` functions are created with 256 MB of memory
  and a 60-second timeout; the previous sizing ran within a few megabytes of
  its limit. Existing functions are not resized automatically.
- Month views, search, insights briefings and backup restores read far less of
  the database on self-hosted installs: month queries now use an index, a
  briefing reads each month once, and a restore writes in one transaction.

### Fixed

- With AI extraction off, an alert from a bank Tidings does not know now
  reaches Needs review also when a footer under it says "unsubscribe" or
  "monthly statement", or links to an address with `/mobile`. Such an alert was
  skipped. Offers still are; a receipt that names the card it was paid with can
  now show up too. See [how Tidings tells them apart](docs/guides/add-a-parser.md#when-your-bank-isnt-supported-yet).
- A bank alert that arrives twice no longer counts twice. Banks sometimes
  re-send the same alert minutes or hours later, and one email could also be
  stored twice when two copies were processed at the same moment. The repeat is
  now kept but ignored, so totals stay right and you get one notification; the
  ignore control's tooltip says it repeats an earlier alert, and restoring it
  brings it back if it really was a second purchase. The API reports the
  original as `duplicate_of_tx_id`. Alerts already stored are unchanged; on a
  dev checkout, `uv run dev/cli/mark_duplicate_alerts.py` previews the repeats
  in your history and `--apply` marks them the same way. AWS variant: rebuild
  and roll the Lambda image to pick this up.
- Statement imports now categorize the way emailed transactions do. A row whose
  merchant you had already filed still landed as miscellaneous, so a statement
  cost you a manual pass over every line. Two things caused it: the review
  screen resolved your rules without aliases, so the raw bank description never
  matched the merchant name your email alerts use; and the import itself wrote
  whatever the review screen had suggested, with no second look. The review
  screen now suggests through the full resolver, and a row still uncategorized
  at import runs the same tiers an email does, AI included when you have it
  enabled. Statement rows also honour auto-ignore rules at write time, as email
  rows already did. Transactions imported before this are untouched.
- Manually added transactions and plain-CSV imports now appear in the
  dashboard. They were stored under a separate identifier that no read path
  looked at, so a hand-entered transaction saved without error and then showed
  up nowhere. Rows already entered surface on upgrade — no re-entry needed, and
  month totals that were missing them will rise accordingly.
- Self-hosted image: a hard refresh or direct link to a dashboard route
  (`/transactions`, `/summary`, …) now serves the app instead of a 404. API
  paths keep their JSON 404.
- Picking a GPT-5.6 model for categorization or daily summaries on the OpenAI
  API provider now works. The API rejected those requests and the error was
  swallowed, so every transaction was filed as "Miscellaneous" and summaries
  came back empty.
- AWS variant: the monthly summary text no longer reports zero transactions on
  installs whose forwarding addresses were not baked into the image (set
  `USER_MAPPINGS`), and emails the Lambda could not parse now appear in Needs
  review — they were being filed under a default user id the dashboard never
  reads.
- A bank email that no parser can read is no longer lost when the AI answers in
  an unexpected form, such as an amount as a number instead of text. A usable
  amount is stored, and anything else waits under Needs review.
- The dashboard summary now loads for a month that follows a month with no
  spending. The API returns `delta_percent: null` when there is no previous
  month to compare against, instead of a value browsers could not parse.
- Deleting, ignoring, restoring or reviewing a transaction now updates the row
  on the Transactions page right away instead of after the next refresh.
- Statement review no longer pre-selects a duplicate for import when a row
  near the start or end of the statement period matches an alert from the
  neighbouring month; it is flagged for review instead.
- Full backups now include budgets for every year you have set, not only the
  current year and the three before it.
- Upcoming charges and daily summaries for past or future months judge each
  charge against that month instead of today's date.
- A dismissed category suggestion now stays dismissed until a newer correction
  arrives, whatever your timezone.
- On the AWS deployment, a dismissed or recovered email in Needs review no
  longer reappears when the same email is delivered again.

### Security

- Dev servers no longer face the network by default (CVE-2026-140097, a
  Vite dev-server remote code execution exploited in the wild since
  2026-12-01). Vite is 7.3.8 in the frontend and 8.4.4 in the docs site. The
  devcontainer publishes its ports on the host's loopback only; set
  `TIDINGS_DEV_BIND` in `.devcontainer/.env` to publish them elsewhere.
  Outside the devcontainer the `make dev-*` targets, Vite and Astro bind
  `DEV_HOST`, which defaults to `127.0.0.1`.
- The image no longer trusts the compromised eMudhra intermediate CAs
  (2026-10-20): the runtime stage upgrades Debian's `ca-certificates`, certifi
  is 2026.10.19, and the build uses uv 0.13.4. Self-hosters should pull the
  new image.
- Docker builds no longer copy the host's `__pycache__` directories into the
  image (the compiled files embedded absolute paths from the build machine).
- The IMAP poller now verifies the mail server's TLS certificate and hostname
  before sending the app password. Self-hosted mail servers with a private CA
  can set `IMAP_CA_FILE`. If the poller ever ran on an untrusted network,
  rotate the IMAP app password.
- Sign-in hardening: after 5 failed password attempts from one address within
  15 minutes, password checks return 429 until the window passes, and
  passwords are capped at 1024 characters. A session cookie is never accepted
  while the signing secret is missing, and agent tokens can no longer turn on
  `auth_bypass_for_dev`; only a signed-in browser session can.
- CSV exports (search, backup and tax) prefix text cells that start with a
  spreadsheet formula character, so merchant or email text can't run as a
  formula. Backup restore removes the prefix again.
- Uploads are size-checked while they stream instead of after being read into
  memory, receipt downloads and deletes refuse paths outside the attachments
  folder, and an S3 restore skips attachment entries that point elsewhere.
- Dependency updates clear all open `pip-audit` advisories, including one in a
  library the daily-summary provider no longer needs.

## [0.1.0] — 2026-07-21

Initial open-source release.

### Security

- Release-time PII protections. Synthetic merchants, amounts, reference
  numbers, card digits, and filenames run throughout the parser fixtures and
  worked examples. A release audit script (`scripts/pii/audit_oss_release.py`)
  scans the shipped tree and runs in CI as a blocking release gate, backed by a
  tracked `pre-push` hook that re-audits the tree before every push.

### Added

- **Journal, Summary, and insights dashboards.** A React + Vite + TypeScript
  app — daily Journal, Summary with monthly trends and category breakdowns,
  budget tracking, transaction search — over a FastAPI backend.
- **Commitment-aware projection.** Per-merchant expected charges (rent on the
  1st, the annual renewal) are derived from your own transaction history alone —
  no bank connection, no new storage — so a mid-month projected month-end reads
  as observed spending plus charges still committed plus an everyday estimate,
  rather than smearing fixed charges across the month. The projection opens one
  shared breakdown sheet wherever it appears.
- **Canadian bank email parsers.** Deterministic parsers for RBC, CIBC, MBNA,
  Simplii, and PC Financial alert emails, plus PDF statement parsers for RBC
  and Simplii chequing, on a shared `TransactionParser` base class.
- **Dual-backend storage.** SQLite for self-hosted installs, DynamoDB for AWS
  deployments, selected automatically from configuration; SQLite runs in WAL
  mode behind a schema-versioned, idempotent migration runner.
- **Self-hosted Docker Compose stack.** `docker compose up` brings up
  FastAPI + React + SQLite; an `imap-poller` sidecar ingests bank alerts from a
  dedicated Gmail account over IMAP and idles until credentials are set.
- **AWS serverless variant.** An alternate ingestion path — email → Amazon
  SES → S3 → Lambda → DynamoDB → notification provider — with a monthly-summary
  Lambda on EventBridge and secrets loaded from SSM Parameter Store.
- **Notifications.** A unified service with Ntfy, Twilio, and AWS SNS providers
  plus a log-only fallback; the active provider is auto-selected from
  environment variables, so zero-config deployments still work.
- **Optional AI, off by default.** Consents in `data/config.json` gate
  OpenAI-powered categorization (`ai_categorization_enabled`), rescue of
  unreadable alerts (`ai_extraction_enabled`), and receipt reading
  (`ai_receipt_parsing_enabled`), each defaulting off unless `OPENAI_API_KEY`
  is set. See [docs/guides/configuration.md](docs/guides/configuration.md).
- **Receipts and the tax pack.** Transactions carry file attachments (photos,
  invoices, PDFs, HEIC converted on upload); optional AI reads a receipt into
  merchant/date/total and proposes its transaction. A `/tax` page groups the
  year into CRA claim lines with evidence status and a zip export. See the
  Attachments and Tax pack sections in
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- **Agent surface.** A bearer-scoped `/api/v1` with a unified
  `{error, code, details}` schema and OpenAPI docs at `/docs`; an append-only
  activity ledger with one-call revert for invertible writes (Settings →
  Activity); `GET /api/v1/whoami`; `GET /llms.txt`; and a read-only hosted demo
  API. See the [agent access guide](docs/guides/agent-access.md).
- **Demo mode.** Seeded sample data (`data/demo.db`) shifts to the current
  month at first load, so new users can explore the full dashboard without
  connecting any real accounts.
- **Add-a-parser path.** Alerts from an unrecognized bank land in a Needs
  review queue; `POST /api/v1/parse-failures/{id}/to-fixture` writes a scrubbed
  fixture pair, `POST /api/v1/parse-failures/retry-all` re-runs the parsers
  across a backlog, and the `add-a-parser` skill builds a conservative parser
  from your quarantined emails. See
  [docs/guides/add-a-parser.md](docs/guides/add-a-parser.md).
- **Onboarding and community docs.** A self-hosted-first README,
  `CONTRIBUTING.md` centered on a bank-parser tutorial, a code of conduct,
  issue and pull-request templates, and Gmail IMAP and notification guides.
  Multi-arch Docker images (`linux/amd64` + `linux/arm64`) publish from CI, and
  the dashboard self-hosts its fonts.
