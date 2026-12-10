#!/usr/bin/env bash
# Recovery drill: data loss -> restore from backup -> verification, with timings.
# Usage: scripts/recovery-drill.sh staging | tee docs/evidence/recovery-drill-$(date +%Y%m%d-%H%M).log
set -euo pipefail
cd "$(dirname "$0")/.."
env="${1:?staging|prod}"; ns="uptime-$env"
now() { date +%s; }
log() { echo "[$(date -u +%H:%M:%S)] $*"; }

api() { # api METHOD PATH [JSON]
  kubectl -n "$ns" exec deploy/uptime-api -c api -- python -c '
import json, os, sys, urllib.request
method, path, body = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None
req = urllib.request.Request("http://127.0.0.1:8000" + path, method=method,
    data=body.encode() if body else None,
    headers={"X-API-Key": os.environ["API_KEY"], "Content-Type": "application/json"})
print(urllib.request.urlopen(req).read().decode())' "$@"
}
count() { api GET /api/monitors | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'; }

log "1. Seed data"
api POST /api/monitors '{"name":"drill-a","url":"https://example.com","interval_seconds":60}' >/dev/null
api POST /api/monitors '{"name":"drill-b","url":"https://example.org","interval_seconds":60}' >/dev/null
before="$(count)"; log "monitors before: $before"

log "2. Backup"
t0="$(now)"
job="drill-backup-$(date +%s)"
kubectl -n "$ns" create job --from=cronjob/db-backup "$job" >/dev/null
kubectl -n "$ns" wait --for=condition=complete --timeout=180s "job/$job"
file="$(kubectl -n "$ns" logs "job/$job" | sed -n 's/^BACKUP_FILE=//p')"
log "backup file: $file ($(( $(now) - t0 ))s)"

log "3. Disaster: all monitor data deleted"
kubectl -n "$ns" exec statefulset/db -- psql -U monitor -d monitor -c "TRUNCATE monitors CASCADE" >/dev/null
log "monitors after disaster: $(count)"

log "4. Restore"
t1="$(now)"
scripts/restore.sh "$env" "$file"
restore_s=$(( $(now) - t1 ))

log "5. Verify"
after="$(count)"; log "monitors after restore: $after"
[ "$after" = "$before" ] && log "RESULT: OK (restore took ${restore_s}s, measured RTO for the data layer)" \
  || { log "RESULT: FAILED ($before expected, $after found)"; exit 1; }
