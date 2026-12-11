#!/usr/bin/env bash
# Collects text evidence (command outputs) into docs/evidence/. Safe to re-run; needs the cluster to be running.
set -uo pipefail
cd "$(dirname "$0")/.."
out="docs/evidence/collected-$(date +%Y%m%d-%H%M).txt"
api="https://api.github.com/repos/warrytheguide/uptime-monitor"

section() { local title="$1"; shift; { printf '\n===== %s =====\n' "$title"; "$@"; } >>"$out" 2>&1 || echo "(command failed)" >>"$out"; }

ci_runs() {
  curl -s "$api/actions/runs?branch=main&per_page=12" | python3 -c '
import json, sys
for r in json.load(sys.stdin)["workflow_runs"]:
    print(r["run_number"], r["name"], r["conclusion"], r["created_at"], r["head_commit"]["message"][:70])'
}

ci_jobs() {
  local id
  id=$(curl -s "$api/actions/runs?branch=main&per_page=30" | python3 -c '
import json, sys
runs = [r for r in json.load(sys.stdin)["workflow_runs"] if r["name"] == "ci" and r["conclusion"] == "success"]
print(runs[0]["id"] if runs else "")')
  [ -n "$id" ] || { echo "no successful ci run found"; return 1; }
  echo "run id: $id"
  curl -s "$api/actions/runs/$id/jobs" | python3 -c '
import json, sys
for j in json.load(sys.stdin)["jobs"]:
    print(j["name"], j["conclusion"])
    for s in j["steps"]:
        print("   ", s["conclusion"], s["name"])'
  curl -s "$api/actions/runs/$id/artifacts" | python3 -c '
import json, sys
for a in json.load(sys.stdin)["artifacts"]:
    print("artifact:", a["name"], a["size_in_bytes"], "bytes")'
}

prom() {
  local pod q
  pod=$(kubectl -n monitoring get pod -l app.kubernetes.io/name=prometheus -o name | head -1)
  for q in "$@"; do
    echo "query: $q"
    kubectl -n monitoring exec "$pod" -c prometheus -- wget -qO- \
      "http://localhost:9090/api/v1/query?query=$(python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$q")"
    echo
  done
}

{ echo "Collected at $(date -u +%FT%TZ)"; echo "Git commit: $(git rev-parse HEAD)"; } >"$out"
section "Tool versions" bash -c 'docker --version; kubectl version --client | head -1; k3d version | head -1; tofu version | head -1'
section "CI: latest runs on main" ci_runs
section "CI: jobs, steps and artifacts of the latest successful run" ci_jobs
section "GitOps: Argo CD applications" kubectl -n argocd get applications
section "Staging: pods" kubectl -n uptime-staging get pods -o wide
section "Staging: deployed image tags" kubectl -n uptime-staging get deploy -o custom-columns=NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas
section "Staging: rollout history" kubectl -n uptime-staging rollout history deploy/uptime-api
section "Staging: secret keys (values are not printed)" bash -c "kubectl -n uptime-staging get secret uptime-secrets -o jsonpath='{.data}' | python3 -c 'import json,sys; print(sorted(json.load(sys.stdin)))'"
section "Prod: pods" kubectl -n uptime-prod get pods
section "Monitoring: pods" kubectl -n monitoring get pods
section "Logging: pods" kubectl -n logging get pods
section "Staging: /metrics" kubectl -n uptime-staging exec deploy/uptime-api -c api -- python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/metrics').read().decode())"
section "Prometheus: SLIs and firing alerts" prom 'uptime:check_lag_ok' 'uptime:api_available' 'uptime:notification_delivery_ratio' 'avg_over_time(uptime:api_available[1h])' 'ALERTS{alertstate="firing"}'
section "Staging: worker log (structured JSON, last 15 lines)" kubectl -n uptime-staging logs deploy/uptime-worker -c worker --tail=15
echo "written: $out"
