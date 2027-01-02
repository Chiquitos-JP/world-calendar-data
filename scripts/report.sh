#!/bin/bash
# Keep one open issue per country that needs attention; close it when the country is fine again.
# A failure for one country is counted and the loop goes on (docs/rules.md, rule 1).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2
failed=0
owner=${GITHUB_REPOSITORY_OWNER:-@me}   # an issue is assigned, or its owner may hear nothing (rule 20)
for file in data/*.json; do
  code=$(basename "$file" .json)
  found=$(python3 scripts/check.py --fresh "$code"); rc=$?
  open=$(gh issue list --state open --label "calendar:$code" --json number -q '.[0].number') || { failed=1; continue; }
  if [ "$rc" -eq 0 ]; then
    [ -z "$open" ] || gh issue close "$open" --comment "Up to date again." || failed=1
    continue
  fi
  [ -n "$found" ] || found="$code	the check itself stopped (exit $rc)"
  echo "$found"
  body=$(cut -f2- <<< "$found" | sed 's/^/- /')
  if [ -n "$open" ]; then
    gh issue edit "$open" --body "$body" > /dev/null || failed=1
  else
    gh label create "calendar:$code" --force > /dev/null || failed=1
    gh issue create --title "$code: calendar needs a check" --label "calendar:$code" --assignee "$owner" --body "$body" || failed=1
  fi
done
exit "$failed"
