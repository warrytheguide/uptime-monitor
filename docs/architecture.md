# Architektúra

```mermaid
flowchart LR
  U[Felhasználó] -->|HTTP| A[API - Flask/gunicorn]
  A --> D[(PostgreSQL)]
  W[Worker] --> D
  W -->|HTTP ellenőrzés| T[Figyelt oldalak]
  W -->|webhook| N[Discord / fogadó]
```

| Komponens | Felelősség |
|---|---|
| API | monitorok kezelése, lekérdezés, státuszoldal; állapotmentes |
| Worker | esedékes ellenőrzések, incidensek, értesítésküldés; több példányban is futhat |
| PostgreSQL | adattárolás, egyben feladatsor és értesítési outbox |
| Migráció | egyszer lefutó feladat az API és a worker indulása előtt |

## Biztonsági megfontolások

- A figyelt URL felhasználói bemenet (SSRF): csak http/https, nem publikus címek tiltva, átirányítást
  nem követ. Ismert maradék kockázat: DNS rebinding az ellenőrzés és a kapcsolódás között.
  A helyi demó `ALLOW_PRIVATE_TARGETS=1` beállítással fut, éles környezetben ez tilos.
- API-kulcs az `/api/` útvonalakon; a státuszoldal publikus, és csak nevet és állapotot mutat.
- Titkok csak környezeti változóban; a `.env` nincs verziókezelve.
- A konténer nem root felhasználóval fut.

## Ismert korlátok

- Egyetlen megosztott API-kulcs, nincs felhasználókezelés.
- A `checks` tábla korlátlanul nő (nincs megőrzési szabály).
- Az értesítés "legalább egyszer" garanciájú, ritkán duplikálódhat.

## Telepítési architektúra

```mermaid
flowchart LR
  Dev[Fejlesztő] -->|push / PR| GH[GitHub]
  GH --> CI[GitHub Actions: teszt, Trivy, SBOM, gitleaks]
  CI -->|image| GHCR[(GHCR)]
  CI -->|staging tag commit| GH
  GH -->|figyeli| Argo[Argo CD a k3d fürtben]
  Argo --> S[uptime-staging]
  Argo --> P[uptime-prod]
  Argo --> M[monitoring: Prometheus, Grafana]
  Argo --> L[logging: Loki, Promtail]
  M -->|scrape /metrics| S
  M -->|scrape /metrics| P
```

- **Környezetek:** két névtér (`uptime-staging`, `uptime-prod`) egy helyi fürtben. Ez a gép erőforrásai miatti
  kompromisszum; éles rendszerben külön fürt lenne (lásd ADR 004).
- **Staging** minden `main` commit után automatikusan frissül. **Prod** csak a `promote-to-prod` workflow által
  nyitott, jóváhagyott pull request összefésülése után (lásd release-process.md).
- **Adatbázis:** PostgreSQL StatefulSet PVC-vel és óránkénti `pg_dump` mentéssel (CronJob).
- **Migráció:** init konténer minden podban; az advisory lock miatt párhuzamosan is biztonságos.
