#!/usr/bin/env bash
# Crawl jobs: document discovery and download only. The archive collectors (i-web, linked
# archives, WordPress) keep checkpoints per collector, so the backlog and the daily refresh take
# turns through one lock in DATA_DIR; the curated sources (fetch, backfill) have a lock of their
# own, and their weekly pass, about a day long, runs beside them. Manual runs take the same locks.
# Every worker and process keeps to the same per-host and per-network limits
# (DATA_DIR/politeness). Runs from the repository it lives in, on any machine.
# Usage: deploy/crawl.sh backlog|refresh|fetch|backfill
set -euo pipefail
cd "$(dirname "$0")/.."
py=.venv/bin/python
cli=.venv/bin/tractanda
data_dir=$($py -c 'from tractanda.config import settings; print(settings.data_dir.resolve())')
mkdir -p "$data_dir/logs"
mode=${1:-backlog}
case "$mode" in
  fetch|backfill) exec 9>"$data_dir/curated-jobs.lock" ;;
  *) exec 9>"$data_dir/archive-jobs.lock" ;;
esac
if [ "$mode" = backlog ]; then
  # The backlog yields: when the refresh holds the lock it waits for its timer's next turn (two
  # minutes after this run), so that the daily pass never queues behind it.
  if ! flock -n 9; then
    echo "Download lock taken by another job; the backlog waits for its next turn"
    exit 0
  fi
else
  flock -w 14400 9
fi
# Complete the issuer chains some commune sites leave out, anchored in the public roots.
if download_ca=$($py scripts/build_download_ca_bundle.py); then
  export SSL_CERT_FILE="$download_ca"
else
  echo "Issuer bundle unavailable; using the normal TLS roots" >&2
fi
workers=${TRACTANDA_DOWNLOAD_WORKERS:-5}
run_stage() {
  # Do not spend requests when the raw directory is below its configured reserve.
  # The shared download function also checks each PDF and ongoing streams.
  if ! $cli storage-check; then
    echo "Download pass paused for raw archive storage; checkpoints retained" >&2
    exit 0
  fi
  echo "$(date -Is) Starting: $*"
  "$@" || echo "Stage failed ($?): $*; checkpoints retained" >&2
}
case "$mode" in
  backlog)
    # Finite per-commune batches preserve fairness; repeated passes drain inventories. i-web, one
    # request at a time on its hosting network, and the linked archives, on sites of their own,
    # run side by side; the limits per host and per network hold across the two processes. A
    # linked archive's turn may last the whole stage: the large ones left ask for a Crawl-delay.
    run_stage $cli iweb sync --page-budget 12 --limit 50 --max-minutes 45 &
    run_stage $cli linked-archive fetch --workers "$workers" --limit 100 --max-minutes 45 &
    wait
    run_stage $cli wordpress fetch --workers "$workers" --limit 100 --max-minutes 45 --commune-max-minutes 2
    ;;
  refresh)
    run_stage $cli access-recheck
    # Oldest refresh first; each run advances across the whole configured archive.
    run_stage $cli linked-archive fetch --workers "$workers" --refresh --limit 25 --max-minutes 30 --commune-max-minutes 2
    run_stage $cli wordpress fetch --workers "$workers" --refresh --limit 25 --max-minutes 30 --commune-max-minutes 2
    run_stage $cli iweb sync --refresh --page-budget 12 --limit 25 --max-minutes 30
    ;;
  fetch)
    # The curated sources in data/communes.yaml; known URLs are conditional requests.
    run_stage $cli fetch
    run_stage $cli catalog
    ;;
  backfill)
    # The curated sources once without the weekly max_follow, for their older documents.
    run_stage $cli fetch --backfill
    run_stage $cli catalog
    ;;
  *) echo "Expected backlog, refresh, fetch or backfill" >&2; exit 2 ;;
esac
echo "$(date -Is) Done: $mode"
