#!/usr/bin/env bash
# Run Claude Code on a Harbor finance task set with WebSearch/WebFetch explicitly disabled.
#
# Usage:
#   HARBOR_REPO=/path/to/harbor-env CLAUDE_OAUTH_ENV=/path/to/.env \
#     ./run.sh <job name> <tasks dir> <jobs dir> <concurrency> [model] [extra harbor args...]
#
# Example:
#   ./run.sh pilot2 "$DATA_DIR/runs/harbor-finance/tasks/pilot2" \
#     "$DATA_DIR/runs/harbor-finance/jobs" 20 claude-sonnet-5-5 \
#     --ae CLAUDE_CODE_AUTO_COMPACT_WINDOW=90000
set -euo pipefail
job=$1; tasks_dir=$2; jobs_dir=$3; conc=$4; model=${5:-claude-sonnet-5-5}; extra=("${@:6}")
harbor=${HARBOR_REPO:?set HARBOR_REPO to the directory with uv/harbor}
oauth_env=${CLAUDE_OAUTH_ENV:?set CLAUDE_OAUTH_ENV to the .env holding CLAUDE_CODE_OAUTH_TOKEN}
token=$(grep '^CLAUDE_CODE_OAUTH_TOKEN=' "$oauth_env" | cut -d= -f2-)
mkdir -p "$jobs_dir"
systemd-run --user --quiet --unit="fin-$job" --collect --working-directory="$harbor" \
  -p StandardOutput="append:$jobs_dir/$job.log" -p StandardError="append:$jobs_dir/$job.log" \
  --setenv=PATH="$PATH" -- \
  uv run harbor run -p "$tasks_dir" -a claude-code -m "anthropic/$model" \
  --ae "CLAUDE_CODE_OAUTH_TOKEN=$token" --ae CLAUDE_FORCE_OAUTH=1 \
  --ak disallowed_tools=Agent,NotebookEdit,WebSearch,WebFetch --ak max_budget_usd=20 \
  "${extra[@]}" -n "$conc" -o "$jobs_dir" --job-name "$job" -y -q
echo "started unit fin-$job; log $jobs_dir/$job.log"
