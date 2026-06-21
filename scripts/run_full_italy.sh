#!/usr/bin/env bash
# Full national crawl, detached. Polite defaults (concurrency 6, 1s/host).
# skip_fresh=on → skips schools already cached (Campania etc.). Incremental
# persistence: results land in SQLite as each site finishes, so this is
# crash/restart safe and progress is visible via `python -m app.cli stats`.
set -uo pipefail
cd "$(dirname "$0")/.."

LOG="data/full_run.log"
SUMMARY="data/full_run_summary.json"

{
  echo "=== full Italy crawl START $(date -Is) ==="
  .venv/bin/python -m app.cli crawl --all > "$SUMMARY" 2>>"$LOG"
  echo "=== END $(date -Is) — summary: ==="
  cat "$SUMMARY"
} >> "$LOG" 2>&1
