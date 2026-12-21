#!/usr/bin/env bash
# One-time GitHub setup for b-hub in this repo. Safe to re-run.
# Creates the labels and the perpetual [BAU] / [LEARN] Hub issues, then prints their numbers
# for the `issue:` field in docs/hubs/BAU.md and docs/hubs/LEARN.md.
set -euo pipefail

label() { gh label create "$1" --color "$2" --description "$3" --force >/dev/null; echo "label $1"; }
label hub            5319e7 "Strategic initiative with a living spec in docs/hubs/"
label spoke          0e8a16 "One PR executing one Hub Plan step"
label band:1         c2e0c6 "Mechanical / docs"
label band:2         fbca04 "Standard feature / fix"
label band:3         d93f0b "High risk / cross-cutting / external boundary"
label tests-approved b60205 "Human-only: allow a deliberate test change"

perpetual() {
  local title="$1" doc="$2" n
  n=$(gh issue list --label hub --state open --search "in:title \"$title\"" --json number --jq '.[0].number')
  if [ -z "$n" ]; then
    n=$(gh issue create --label hub --title "$title" \
      --body "Perpetual umbrella Hub. Spec: \`$doc\`. Every chore/experiment is a sub-issue." \
      | grep -oE '[0-9]+$')
  fi
  echo "$title -> #$n  (set issue: $n in $doc)"
}
perpetual "[BAU] Business as usual" docs/hubs/BAU.md
perpetual "[LEARN] Experiments and spikes" docs/hubs/LEARN.md
