# Uptime monitor

Weboldalakat figyelő szolgáltatás: a regisztrált URL-eket időzítve ellenőrzi, tartós leállásnál incidenst nyit és
webhook-értesítést küld, helyreálláskor lezárja az incidenst. A projekt lényege nem maga az alkalmazás, hanem a
**reprodukálható fejlesztési és üzemeltetési folyamat** körülötte: automatizált tesztek és biztonsági kapuk,
GitOps alapú kiadás két környezetbe, megfigyelhetőség SLO-kkal, kipróbált helyreállítás.

| Réteg | Megoldás |
|---|---|
| Belépési pont | REST API (Flask/gunicorn) és egyszerű státuszoldal |
| Tartós adattárolás | PostgreSQL 16 (egyben feladatsor és értesítési outbox) |
| Kiegészítő feldolgozás | worker: időzített ellenőrzések, incidenskezelés, webhook-integráció újrapróbálással |
| Csomagolás | Docker (többlépcsős image), GHCR |
| Helyi környezet | Docker Compose |
| CI | GitHub Actions: lint, tesztek, titokkeresés, manifest-ellenőrzés, Trivy, SBOM |
| Telepítés | Kubernetes (k3d), Kustomize, Argo CD (GitOps), Sealed Secrets |
| Infrastruktúra | OpenTofu (platform), k3d konfig |
| Megfigyelhetőség | Prometheus, Grafana, Loki, SLO-k és riasztások |

A követelmények és a hozzájuk tartozó bizonyítékok térképe: **[docs/megfeleles.md](docs/megfeleles.md)**.

## Gyors indítás (helyi, Docker Compose)

Szükséges: Docker (Compose v2), `make`, `openssl`. Windows alatt WSL2-ben futtasd, a projekt a WSL saját
fájlrendszerében legyen (pl. `~/uptime-monitor`), ne a `/mnt/c` alatt.

```sh
make up      # .env generálás véletlen titkokkal, build, indítás
make test    # lint + 27 teszt eldobható PostgreSQL ellen
make down    # leállítás (az adatok a pgdata volume-ban megmaradnak)
```

- Státuszoldal: http://localhost:8000/
- Demó célpont és webhook-fogadó: http://localhost:9000/

## API

Minden `/api/` kéréshez `X-API-Key` fejléc kell (értéke a `.env` fájlban).

| Metódus | Útvonal | Leírás |
|---|---|---|
| POST | `/api/monitors` | `{"name", "url", "interval_seconds"}` |
| GET | `/api/monitors` | lista |
| GET | `/api/monitors/{id}` | állapot, 24 órás uptime, ellenőrzések, incidensek |
| DELETE | `/api/monitors/{id}` | törlés |
| GET | `/healthz`, `/readyz` | folyamat él / adatbázis elérhető |
| GET | `/metrics` | Prometheus-metrikák (csak a fürtön belül elérhető) |

## Dokumentált felhasználói folyamatok

Előkészítés: `set -a; . ./.env; set +a`

### 1. Monitor felvétele és lekérdezése

```sh
curl -X POST localhost:8000/api/monitors -H "X-API-Key: $API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"demo","url":"http://demo-target:9000/health","interval_seconds":5}'
curl localhost:8000/api/monitors/1 -H "X-API-Key: $API_KEY"
```

### 2. Leállás, incidens, értesítés, helyreállás

```sh
curl -X POST localhost:9000/toggle/site    # a demó oldal elromlik
# kb. 15 mp múlva (3 egymás utáni hiba): DOWN, incidens, értesítés
curl localhost:9000/webhooks
curl -X POST localhost:9000/toggle/site    # megjavul: az incidens lezárul, UP értesítés
```

### 3. Hiba- és helyreállítási útvonal

```sh
curl -X POST localhost:9000/toggle/webhook   # a webhook-fogadó 503-at ad
curl -X POST localhost:9000/toggle/site      # leállás: az értesítés nem megy ki
docker compose logs worker                   # "notification failed", növekvő várakozás
curl -X POST localhost:9000/toggle/webhook   # a következő próbálkozás célba ér

docker compose kill worker                   # váratlan leállás
docker compose up -d worker                  # a félbemaradt feladat a lease lejárta után újraindul
```

A fürtön futó rendszer folyamatai (adatbázis-helyreállítás, hibás kiadás visszavonása, kiadás prodra):
[docs/recovery.md](docs/recovery.md), [docs/release-process.md](docs/release-process.md).

## Kubernetes és GitOps

Teljes, lépésenkénti leírás és hibaelhárítás: [docs/runbook.md](docs/runbook.md).

```sh
make cluster && make platform   # k3d fürt, Argo CD és Sealed Secrets (OpenTofu)
make seal                       # titkok titkosítása, az eredményt commitold
git push                        # CI: teszt, vizsgálatok, image, a staging címke frissítése a Gitben
make root                       # innentől az Argo CD a Gitből építi fel és tartja fenn a környezetet
```

| Elérés | Tartalom |
|---|---|
| http://staging.localtest.me:8080 | staging |
| http://prod.localtest.me:8080 | éles (prod) |
| `kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80` | Grafana |
| `kubectl -n argocd port-forward svc/argocd-server 8081:80` | Argo CD |

Ha a `*.localtest.me` nevek nem oldódnak fel, használd: `curl -H 'Host: staging.localtest.me' http://127.0.0.1:8080/`.

## Repository felépítése

```
monitor/      api.py, worker.py, checker.py, state.py, targets.py, migrations/
tests/        unit és integrációs tesztek (valódi PostgreSQL ellen)
tools/        demo_target.py (törhető célpont és webhook-fogadó)
deploy/       Kubernetes: base + staging/prod overlay (Kustomize), Argo CD alkalmazások, monitoring, ops
infra/        OpenTofu: Argo CD és Sealed Secrets
k3d/          helyi fürt leírása
scripts/      titkok titkosítása, visszaállítás, helyreállítási és visszavonási próba, bizonyítékgyűjtés
.github/      CI, prod kiadás (promote), Dependabot
docs/         architektúra, döntések (ADR), SLO-k, runbook, kiadás, biztonság, helyreállítás, AI-használat
docs/evidence valódi parancskimenetek és napló-részletek (szöveges bizonyítékok)
```
