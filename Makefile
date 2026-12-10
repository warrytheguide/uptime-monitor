.PHONY: env up down test logs cluster platform seal root cluster-down

env:   ## create .env with random secrets (never committed)
	@test -f .env || printf 'POSTGRES_PASSWORD=%s\nAPI_KEY=%s\n' "$$(openssl rand -hex 16)" "$$(openssl rand -hex 24)" > .env

up: env
	docker compose up -d --build

down:
	docker compose down

test: env
	docker compose --profile test run --rm --build tests
	docker compose --profile test rm -sf testdb

logs:
	docker compose logs -f api worker

# --- Kubernetes / GitOps (run inside WSL; see docs/runbook.md) ---
cluster:      ## local k3d cluster
	k3d cluster create --config k3d/cluster.yaml

platform:     ## Argo CD + Sealed Secrets with OpenTofu
	cd infra && tofu init && tofu apply -auto-approve

seal:         ## encrypt per-environment secrets (commit the result)
	./scripts/seal-secrets.sh

root:         ## hand the cluster over to Git (app of apps)
	kubectl apply -f deploy/argocd/root.yaml

cluster-down:
	k3d cluster delete uptime
