#!/usr/bin/env bash
# Rollback drill (staging): a broken release is pushed to Git, the old version keeps serving, then the change is reverted.
# Usage: scripts/rollback-drill.sh | tee docs/evidence/rollback-$(date +%Y%m%d-%H%M).txt
set -euo pipefail
cd "$(dirname "$0")/.."
ns=uptime-staging
file=deploy/overlays/staging/kustomization.yaml
log() { echo "[$(date -u +%H:%M:%S)] $*"; }
health() { curl -s -o /dev/null -w '%{http_code}' -H 'Host: staging.localtest.me' http://127.0.0.1:8080/healthz || true; }
show() { kubectl -n "$ns" get pods -l app.kubernetes.io/name=uptime-api; log "ingress /healthz: HTTP $(health)"; }
refresh() { kubectl -n argocd annotate application uptime-staging argocd.argoproj.io/refresh=hard --overwrite >/dev/null; }

[ -z "$(git status --porcelain --untracked-files=no -- . ':!docs/evidence')" ] || { echo "working tree not clean"; exit 1; }
git pull --rebase --autostash -q
good=$(grep -oP 'newTag: \K\S+' "$file")
log "0. State before the drill: image tag $good"; show

log "1. Push a broken release (image tag that does not exist)"
sed -i "s|newTag: .*|newTag: sha-0000000|" "$file"
git commit -q -m "drill: broken release sha-0000000 [skip ci]" -- "$file"
git push -q
t0=$(date +%s); refresh
for i in 1 2 3 4 5 6 7 8; do sleep 10; log "after $(( $(date +%s) - t0 ))s"; show; done
kubectl -n "$ns" get events --sort-by=.lastTimestamp | grep -iE "pull|backoff|fail" | tail -4 || true

log "2. Roll back with git revert"
git revert -n HEAD
git commit -qm "revert: restore working staging release $good [skip ci]"
git push -q
t1=$(date +%s); refresh
until kubectl -n "$ns" rollout status deploy/uptime-api --timeout=10s >/dev/null 2>&1; do sleep 5; done
log "rollback finished after $(( $(date +%s) - t1 ))s"; show
log "Tag now: $(grep -oP 'newTag: \K\S+' "$file") (expected $good)"
