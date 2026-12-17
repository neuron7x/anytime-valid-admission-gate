#!/bin/sh
# Apply the repository's merge policy and security settings on GitHub. Idempotent; needs an authenticated `gh`
# with admin rights on the repository. Usage: tools/github_setup.sh [owner/repo]   (default: the current origin)
set -eu
R=${1:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}
cd "$(dirname "$0")/.."
fail=0
step() { printf '%-44s' "$1"; shift; if out=$("$@" 2>&1); then echo ok; else echo "FAILED: $out"; fail=1; fi; }

# Squash or rebase only, so main stays linear; branches go away after merge; no wiki or projects to drift.
step "merge methods, branch cleanup, features" gh api -X PATCH "repos/$R" --input - <<'JSON'
{"allow_squash_merge": true, "allow_rebase_merge": true, "allow_merge_commit": false, "allow_auto_merge": true,
 "delete_branch_on_merge": true, "squash_merge_commit_title": "PR_TITLE", "squash_merge_commit_message": "PR_BODY",
 "has_wiki": false, "has_projects": false,
 "description": "Admission gate for training data: sandboxed verification, self-made canaries, anytime-valid bounds, a tamper-evident ledger"}
JSON
step "secret scanning and push protection" gh api -X PATCH "repos/$R" --input - <<'JSON'
{"security_and_analysis": {"secret_scanning": {"status": "enabled"}, "secret_scanning_push_protection": {"status": "enabled"}}}
JSON
step "private vulnerability reporting" gh api -X PUT "repos/$R/private-vulnerability-reporting"
step "dependency vulnerability alerts" gh api -X PUT "repos/$R/vulnerability-alerts"

# The ruleset for main: create it, or replace the one with the same name.
id=$(gh api "repos/$R/rulesets" -q '.[] | select(.name == "main") | .id')
if [ -n "$id" ]; then
  step "ruleset main (update $id)" gh api -X PUT "repos/$R/rulesets/$id" --input .github/rulesets/main.json
else
  step "ruleset main (create)" gh api -X POST "repos/$R/rulesets" --input .github/rulesets/main.json
fi
exit $fail
