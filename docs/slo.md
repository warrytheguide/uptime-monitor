# SLI / SLO

A mérőszámokat az API `/metrics` végpontja adja az adatbázisból, így több replika mellett is helyes.
Az ablak 7 nap (a helyi Prometheus megőrzése 15 nap; éles rendszerben 28–30 nap lenne).

| # | SLI | SLO | Mérés (PromQL) |
|---|---|---|---|
| 1 | Ütemezési pontosság: az idő hányad részében van az ellenőrzések késése 30 s alatt | 99% | `avg_over_time(uptime:check_lag_ok[7d])` |
| 2 | API elérhetőség (Prometheus eléri a `/metrics`-et, ami az adatbázist is használja) | 99,5% | `avg_over_time(uptime:api_available[7d])` |
| 3 | Értesítések kézbesítési aránya (nem adtuk fel) | 99% | `uptime:notification_delivery_ratio` |

Hibakeret: az 1. SLO-nál 7 nap alatt kb. 100 perc megengedett késés, a 2. SLO-nál kb. 50 perc kiesés.

## Riasztások (`deploy/monitoring/extras/slo-rules.yaml`)

| Riasztás | Feltétel | Mit jelent |
|---|---|---|
| UptimeWorkerStalled | késés > 60 s, 2 percig | a worker nem fut vagy elakadt |
| UptimeApiDown | az API nem elérhető, 2 percig | API/adatbázis hiba |
| UptimeAvailabilityFastBurn | a hibakeret 14,4-szeres sebességgel fogy 1 órán át | gyors égés (súlyos kiesés) |
| UptimeNotificationsFailing | 30 percen belül feladott értesítés | a webhook tartósan hibás |
| UptimeNotificationBacklog | > 10 függő értesítés, 10 percig | torlódás |

## Dashboard

Grafana: „Uptime monitor” (monitorok állapota, késés, ellenőrzések, értesítések, SLO-értékek, naplók).
Naplók: strukturált JSON, a Promtail gyűjti, a Loki tárolja; lekérdezés: `{namespace="uptime-staging"} | json`.

A tényleges mérési eredmények és képernyőképek helye: [evidence/README.md](evidence/README.md).
