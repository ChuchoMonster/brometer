---
name: ai-build-preflight
description: Review architecture, data leakage risks, and data quality before starting or shipping a software or AI build. Plan checks or verify them against safe test fixtures.
argument-hint: "[plan|verify] [build or feature]"
---

# AI build preflight

Use $ARGUMENTS and the conversation to identify the build, its users, and the workflow under review. Default to **plan** for a new build and **verify** only when requested. Combine the relevant build types below. Include the coding environment even when the finished product has no model. Keep the review technical and leave governance out.

In plan mode, inspect relevant non-sensitive design materials, schemas, and configuration when available. State assumptions and propose concrete checks with expected results. In verify mode, inspect relevant implementation and run existing checks or bounded local checks using synthetic or explicitly approved non-sensitive fixtures and test credentials. Prefer existing project tests. Review test commands and their targets before running them. Skip checks that need production access, live writes, sensitive inputs, broader permissions, or unapproved outbound calls. Use local stubs for external systems when available. A skipped or proposed check provides no passing evidence. Keep source files and configuration unchanged unless the user asks for changes.

## Architecture and leakage checklist

- **Coding environment.** Scope the agent to the relevant repo and files. Use a sandbox or isolated dev environment, with production credentials, data exports, and sensitive files outside readable paths. Use realistic synthetic fixtures and separate test credentials. Limit connectors and outbound access to what the task requires. Treat Git ignore rules as version-control settings.
- **Provider and tool boundaries.** Verify the applicable account and environment settings for model requests, attachments, tool output, retention, and training before sensitive data is introduced. Record unknowns. Inspect safe configuration or documentation without opening secret files or echoing sensitive values.
- **Trace the data.** Follow one representative record from source through ingestion, transformations, storage, model or third-party requests, and output. Include debug logs, traces, error reports, caches, indexes, and exports. Identify the minimum fields, acting identity, and authorization check at each boundary.
- **Enforce access in code.** Scope retrieval and tool calls to the authenticated user or tenant before sending any context to the model. Enforce permissions on direct endpoints and exports too. Keep joins, totals, validation, and business rules in deterministic code or SQL. Treat model output as untrusted input before it can trigger a write or external action.

## Data QA

| Layer | Check and expected evidence |
|---|---|
| Source and ingestion | Name the authoritative source and what one row or document represents. Check schema, required fields, types, unique keys, duplicates, freshness, and completeness. Confirm invalid inputs fail clearly or are quarantined. |
| Transformations | Reconcile counts and totals against independent source values. Check join cardinality and dropped rows, null versus zero, date and time-zone boundaries, units, and rounding. Trace a few individual records through the normal entry point. |
| Expected results | Use a small, versioned set of independently verified examples. Include ordinary cases, edge cases, and cases that should yield no result or need review. For AI behavior, keep some examples out of tuning and rerun them when prompts, models, retrieval, or parsing change. |
| Leakage | Use fake users or tenants with distinct synthetic markers. Confirm each can retrieve its own marker and cannot retrieve the other's. Where observable, check retrieved context, model requests, responses, logs, caches, and exports. Exercise the normal user flow and relevant direct endpoints in the test environment. Treat any unauthorized disclosure as a release blocker. |

## Add checks by build type

| Build | Additional checks |
|---|---|
| Dashboard or reporting | Reconcile totals and subtotals. Test filters, time windows, and row-level access in the UI and exports. |
| Document Q&A or RAG | Score authorized retrieval separately from grounded answers and citation quality. Check missing or stale evidence and verify that revocation and deletion reach indexes and caches. |
| Extraction or classification | Score per field or class, especially rare and costly errors. Validate the output schema and check routing for ambiguous cases. |
| Agent that takes actions | Start read-only. In a local test or stub, check tool choice, target identity, argument validation, and confirmation for sensitive writes. Verify retries, timeouts, and partial failures cannot duplicate actions. |
| Predictive model or fine-tuning | Check for overlap across evaluation and training, including near-duplicates, shared entities, and future information. Split by entity or time where appropriate and report performance for relevant subgroups. |

## Also check (added 2026-11-10)

| Area | Check and expected evidence |
|---|---|
| Secrets | `scripts/check.sh` runs gitleaks and passes. `.env` files are git-ignored. No keys in code, config, tests or CI logs. |
| Data off GitHub | Data files (spreadsheets, CSVs, PDFs, exports, dumps) are ignored. Only small fake files in `fixtures/` or `test-data/` are committed. |
| Backups | The host's backups are on. The restore test loads the latest backup and row counts match live. A backup never restored counts as **Not verified**. |
| Structure changes | Every database structure change has an undo step. |
| Duplicate writes | A retried save or action can't create duplicates or repeat itself. |
| Errors | No code turns a failure into an empty result ("nothing found"). Errors are thrown, retried or recorded where someone will see them. |
| Watchdog | Each key feature has a `/health` check for "has it done its job recently", and the daily watchdog runs. |
| Previews | Previews use the test database (proved by a marker row) and never message real people or charge money. |
| Packages | Dependabot is on, and there are no known-unsafe packages without a plan. |
| Paid APIs | Endpoints that call paid APIs are rate-limited. Spending caps are set, or listed for John. |
| User deletion | Deleting a user removes them from the database, files, caches and indexes. |
| Public repo | If the repo is public, no data or AI output appears in Actions logs or comments. |

## Report back

Summarize the data flow and the highest-priority gaps. Provide a QA table with the check, expected result, status, and evidence or next step. Use **Pass** or **Fail** only for checks actually verified. Use **Planned**, **Not verified** with the reason, or **Not applicable** with a brief explanation elsewhere. Report counts and sanitized evidence rather than raw records, credentials, or prompt payloads.

For a new build, propose one end-to-end synthetic workflow through the normal entry point with an independently verified result and an access-denied case where applicable. Identify what must pass before real data is connected or permissions are expanded.
