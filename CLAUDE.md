# Brometer

"A barometer for bros": where well-known self-improvement voices lean on common questions, each with a
word-for-word quote. Plain-HTML site (`site/`) reading John's own Supabase project. Private repo.

- `site/` is the whole public site. Only this folder is ever served or deployed.
- `server.py` + `./brometer.sh` run the site on John's Mac with the laptop-only archive search.
- `supabase/consensus.sql` rebuilds the whole database; `supabase/mksql.py` writes it.
- The transcripts and advice library live in the separate private project `../coach-corpus`
  (or `BROMETER_CORPUS`). Never copy library files into this project. Scoring (`stances.py`) lives there.
- Laptop scripts that touch the library run with the Watts venv Python, as `brometer.sh` does.
- Supabase: John's own account only, never a client's.

Adding a person or more material: see README.md.

Status: building
<!-- Change to "Status: launched" on launch day. That switches on the scheduled QA. -->

## How every change ships

Set up 2026-12-10 by the new-build skill. This section marks the project as covered by John's process.

**Commands**: checks `./scripts/check.sh` · preview `./brometer.sh` on the Mac (no host yet) · live none yet
**Host** none yet · **Database** Supabase (John's own project; no test database yet) · **QA schedule** monthly after launch

### Every change, without John having to ask
1. Branch off `main`. Never commit or push straight to `main` (the pre-push hook and Claude's push
   lock both refuse it).
2. Plan it with the engineering-checklist skill (Pass 1) before writing code, building on
   `docs/data-model.md`. Stop for John's approval only on stop-and-ask features (data structure
   changes, money, messages to real people, bulk changes to client data). Small fixes skip the plan.
3. Write tests with the change. A bug fix gets a test that fails without the fix.
4. Verify it with the engineering-checklist (Pass 2), which includes running `./scripts/check.sh`.
5. Run `codex review --base main` on the local branch, before pushing. Fix what it finds, or note
   why a finding is wrong. Re-run after any fix until it's clean.
6. Ask John to push, only when the feature does everything he asked, tested the way a user would
   use it, with Pass 2 passing and Codex clean. Tell him in one or two plain sentences what's done
   and anything skipped or partly working; then push, which pops up his approval prompt
   (`.claude/settings.json`). Never push half-done work to "see if it's ready."
7. Push the branch and open a pull request. GitHub runs the same checks; red means do not merge.
   Post the Codex review as a PR comment starting `Codex review for <full commit id of the PR's
   latest commit>`; if anything changes after that, re-run Codex. The merge guard refuses the merge
   without it.
8. Give John the preview link and a plain-English summary of what changed and what was checked.
9. Merge only after John approves (`gh pr merge --squash --delete-branch`, which pops up John's
   approval prompt), then confirm the live version runs the new code. Always ask, even for tiny
   changes. Never merge any other way.

### Milestones: run the full preflight (ai-build-preflight skill, verify mode) automatically
- Before real data is connected for the first time.
- Before launch. Then set `Status: launched` above.

### Standing rules for this project
- **An error is never "nothing found."** Throw, retry, or record the error where someone will see it.
- **Something must notice when a feature goes quiet**: every key feature gets a check in `/health`.
- **Previews use the test database**, never live data, and never message real people.
- **Database structure changes ship with their undo step**, in the same PR.
- **Writes can't run twice**: retries must not create duplicates or repeat external actions.
- **Deleting a user deletes them everywhere**: database, files/photos, caches, search indexes.
- **Paid APIs are rate-limited** in code.
- **Data files stay off GitHub** (the .gitignore does this; never force-add one).
