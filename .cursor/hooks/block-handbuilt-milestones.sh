#!/bin/bash
# Block posting with hand-built milestones.json (must use .run/milestones.built.json).
set -euo pipefail

input=$(cat)
command=$(echo "$input" | jq -r '.command // empty')

if [[ "$command" =~ python[[:space:]]+-m[[:space:]]+src\.main ]] \
  && [[ "$command" =~ --milestones-file[[:space:]]+milestones\.json ]]; then
  if [[ ! -f .run/milestones.built.json ]]; then
    echo '{
      "permission": "deny",
      "user_message": "Use .run/milestones.built.json from the build script, not a hand-written milestones.json.",
      "agent_message": "Blocked src.main with milestones.json — run build_milestones.py first and use .run/milestones.built.json."
    }'
    exit 2
  fi
fi

echo '{"permission": "allow"}'
