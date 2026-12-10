#!/usr/bin/env bash
# Usage: scripts/restore.sh <staging|prod> <backup file name, e.g. uptime-20261209T101500Z.dump>
set -euo pipefail
cd "$(dirname "$0")/.."
export NAMESPACE="uptime-$1" BACKUP_FILE="$2"
job="$(envsubst '${NAMESPACE} ${BACKUP_FILE}' < deploy/ops/restore-job.yaml | kubectl create -f - -o name)"
kubectl -n "$NAMESPACE" wait --for=condition=complete --timeout=300s "$job"
kubectl -n "$NAMESPACE" logs "$job"
