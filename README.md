# Uptime monitor

Weboldalakat figyelő szolgáltatás: a regisztrált URL-eket időzítve ellenőrzi, leállásnál incidenst
nyit és webhook-értesítést küld, helyreálláskor lezárja.

## Gyors indítás

Szükséges: Docker (Compose v2), `make`, `openssl`. Windows alatt WSL2-ben futtasd.

```sh
make up      # .env generálás véletlen titkokkal, build, indítás
make test    # lint + unit + integrációs tesztek eldobható PostgreSQL-lel
make down    # leállítás (az adatok a pgdata volume-ban megmaradnak)
```

- Státuszoldal: http://localhost:8000/
- Demó célpont és webhook-fogadó: http://localhost:9000/

Discord-értesítéshez írd a `.env` fájlba: `WEBHOOK_URL=<a csatorna webhook URL-je>`.

## API

Minden `/api/` kéréshez `X-API-Key` fejléc kell (értéke a `.env` fájlban).

| Metódus | Útvonal | Leírás |
|---|---|---|
| POST | `/api/monitors` | `{"name", "url", "interval_seconds"}` |
| GET | `/api/monitors` | lista |
| GET | `/api/monitors/{id}` | állapot, 24 órás uptime, ellenőrzések, incidensek |
| DELETE | `/api/monitors/{id}` | törlés |
| GET | `/healthz`, `/readyz` | folyamat él / adatbázis elérhető |

## Felhasználói folyamatok

Előkészítés: `set -a; . ./.env; set +a`

### 1. Monitor felvétele és lekérdezése

```sh
curl -X POST localhost:8000/api/monitors -H "X-API-Key: $API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"demo","url":"http://demo-target:9000/health","interval_seconds":5}'
curl localhost:8000/api/monitors/1 -H "X-API-Key: $API_KEY"
```

### 2. Leállás és helyreállás

```sh
curl -X POST localhost:9000/toggle/site    # elromlik
# kb. 15 mp múlva (3 egymás utáni hiba): DOWN, incidens, értesítés
curl localhost:9000/webhooks
curl -X POST localhost:9000/toggle/site    # megjavul: incidens lezárva, UP értesítés
```

### 3. Hibaút: nem elérhető webhook, leálló worker

```sh
curl -X POST localhost:9000/toggle/webhook   # a fogadó 503-at ad
curl -X POST localhost:9000/toggle/site      # leállás: az értesítés nem megy ki
docker compose logs worker                   # "notification failed", növekvő várakozás
curl -X POST localhost:9000/toggle/webhook   # a következő próbálkozás célba ér

docker compose kill worker                   # váratlan leállás
docker compose up -d worker                  # a félbemaradt feladat a lease lejárta után újraindul
```

## Kubernetes és GitOps (rövid összefoglaló)

A teljes lépéssor és a hibaelhárítás: [docs/runbook.md](docs/runbook.md).

```sh
make cluster && make platform   # k3d fürt, Argo CD és Sealed Secrets (OpenTofu)
make seal                       # titkok titkosítása, az eredményt commitold
git push                        # CI: teszt, vizsgálatok, image, staging frissítése
make root                       # innentől az Argo CD a Gitből építi fel a környezetet
```

| Cím | Tartalom |
|---|---|
| http://staging.localtest.me:8080 | staging |
| http://prod.localtest.me:8080 | éles |
| `kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80` | Grafana (dashboard + naplók) |
| `kubectl -n argocd port-forward svc/argocd-server 8081:80` | Argo CD felület |

Dokumentáció: [architektúra](docs/architecture.md) · [kiadás és visszaállítás](docs/release-process.md) ·
[biztonság](docs/security.md) · [SLO-k](docs/slo.md) · [helyreállítás](docs/recovery.md) ·
[üzemeltetési kézikönyv](docs/runbook.md) · [AI-használat](docs/ai-usage.md) · [bizonyítékok](docs/evidence/README.md)

## Felépítés

```
monitor/      api.py, worker.py, checker.py, state.py, targets.py, migrations/
tests/        test_unit.py, test_integration.py
tools/        demo_target.py (törhető célpont és webhook-fogadó)
deploy/       Kubernetes: base + staging/prod overlay (Kustomize), Argo CD alkalmazások, monitoring
infra/        OpenTofu: Argo CD és Sealed Secrets telepítése
k3d/          helyi fürt leírása
scripts/      titkok titkosítása, visszaállítás, helyreállítási próba
.github/      CI, kiadás (promote), Dependabot
docs/         architektúra, döntések (ADR), SLO-k, runbook, AI-használat, bizonyítékok
```
