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
| API | monitorok kezelése, lekérdezés, státuszoldal, `/metrics`; állapotmentes, több replikában fut |
| Worker | esedékes ellenőrzések, incidensek, értesítésküldés; több példányban is futhat |
| PostgreSQL | adattárolás, egyben feladatsor (`FOR UPDATE SKIP LOCKED`) és értesítési outbox |
| Migráció | init konténer minden podban; az advisory lock miatt párhuzamosan is biztonságos |

## Adatfolyam és hibatűrés

1. A worker egy tranzakcióban lefoglal egy esedékes monitort (lease, alapból 60 s), elvégzi az ellenőrzést, és az
   eredményt csak akkor írja, ha a lease még az övé (elavult eredmény nem írható).
2. Három egymás utáni hiba után incidens nyílik, és ugyanabban a tranzakcióban értesítési feladat (outbox) keletkezik.
3. Az értesítést külön lépés küldi, exponenciális várakozással és legfeljebb 8 próbával; ugyanazon incidens
   értesítései sorrendben mennek ki.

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
  kompromisszum; éles rendszerben külön fürt lenne ([ADR 004](adr/004-k3d-kustomize-argocd.md)).
- **Staging** minden `main` commit után automatikusan frissül. **Prod** csak a `promote-to-prod` workflow által
  nyitott, ellenőrzésen átment és jóváhagyott pull request összefésülése után ([ADR 008](adr/008-promotion-by-pull-request.md)).
- **Adatbázis:** PostgreSQL StatefulSet PVC-vel és óránkénti `pg_dump` mentéssel (CronJob).
- **Ingress:** csak `/`, `/api`, `/healthz`, `/readyz` érhető el kívülről; a `/metrics` nem.
- **Hálózat:** a NetworkPolicy csak az alkalmazás podjainak engedi az adatbázis elérését. Az újonnan indult pod az
  első néhány másodpercben még tiltva lehet (a mérés a [recovery.md](recovery.md)-ben), ezért a mentő és visszaállító
  feladatok megvárják az adatbázist.

## Biztonsági megfontolások

- A figyelt URL felhasználói bemenet (SSRF): csak http/https, nem publikus címek tiltva, átirányítást nem követ.
  Ismert maradék kockázat: DNS rebinding az ellenőrzés és a kapcsolódás között. A helyi Compose demó
  `ALLOW_PRIVATE_TARGETS=1` beállítással fut, a Kubernetes-ben ez tiltva van.
- API-kulcs az `/api/` útvonalakon; a státuszoldal publikus, és csak nevet és állapotot mutat.
- A részletes biztonsági leírás: [security.md](security.md).

## Ismert korlátok

- Egyetlen megosztott API-kulcs, nincs felhasználókezelés.
- A `checks` tábla korlátlanul nő (nincs megőrzési szabály).
- Az értesítés "legalább egyszer" garanciájú, ritkán duplikálódhat.
- Webhook beállítása nélkül az értesítések `pending` állapotban gyűlnek (a 10 feletti halmozódásra riasztás van).
- A Loki perzisztencia nélkül fut (a naplók újraindításkor elvesznek); az Alertmanager nem küld értesítést.
- A staging és a prod ugyanazon a fürtön fut.
