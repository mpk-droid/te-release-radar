#!/bin/bash
# Block live Slack post unless validation passed.
set -euo pipefail

input=$(cat)
command=$(echo "$input" | jq -r '.command // empty')

if [[ "$command" =~ python[[:space:]]+-m[[:space:]]+src\.main ]] \
  && [[ ! "$command" =~ --dry-run ]] \
  && [[ "$command" =~ milestones ]]; then
  if [[ ! -f .run/validation.passed ]]; then
    echo '{
      "permission": "deny",
      "user_message": "Post blocked: run validate_output.py after dry-run first (weekly release radar skill).",
      "agent_message": "Missing .run/validation.passed. Complete MCP pull, build, dry-run, and validate_output.py before posting."
    }'
    exit 2
  fi
fi

echo '{"permission": "allow"}'
