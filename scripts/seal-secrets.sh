#!/usr/bin/env bash
# Generates random secrets for each environment and encrypts them with the cluster's Sealed Secrets key.
# The result (sealed-secret.yaml) is safe to commit. Optional: WEBHOOK_URL=<discord url> ./scripts/seal-secrets.sh
set -euo pipefail
cd "$(dirname "$0")/.."
command -v kubeseal >/dev/null || { echo "kubeseal is required (see docs/runbook.md)"; exit 1; }

for env in staging prod; do
  out="deploy/overlays/$env/sealed-secret.yaml"
  if [ -f "$out" ] && [ "${FORCE:-0}" != 1 ]; then
    echo "$out exists, skipping (FORCE=1 rotates it; the DB password of an existing volume must then be changed too)"
    continue
  fi
  pw="$(openssl rand -hex 16)"
  args=(--from-literal=POSTGRES_PASSWORD="$pw"
        --from-literal=DATABASE_URL="postgresql://monitor:${pw}@db:5432/monitor"
        --from-literal=API_KEY="$(openssl rand -hex 24)")
  [ -n "${WEBHOOK_URL:-}" ] && args+=(--from-literal=WEBHOOK_URL="$WEBHOOK_URL")
  kubectl create secret generic uptime-secrets -n "uptime-$env" "${args[@]}" --dry-run=client -o yaml \
    | kubeseal --controller-name sealed-secrets --controller-namespace sealed-secrets --format yaml > "$out"
  echo "wrote $out"
done
