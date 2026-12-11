#!/bin/sh
# The ONE list of checks for this project. GitHub (checks.yml), the pre-push hook and Claude all run
# this script, so they can never disagree. A failure here means: do not push, do not merge.
set -e
cd "$(git rev-parse --show-toplevel)"

echo "check: secret scan (gitleaks)"
# --redact: if a key is found, its value is never printed.
gitleaks git --no-banner --redact . || { echo "check: a secret was found, see the file and line above. Not pushed."; exit 1; }

# ---- Project checks: fill these in with the project's real commands ----
echo "check: lint"
python3 -m compileall -q server.py supabase scripts tests
echo "check: type-check"
echo "  (none: this project has no type checker)"
echo "check: tests"
python3 -m unittest discover -s tests -v
node --test tests/*.test.js
# -------------------------------------------------------------------------

echo "check: all passed"
