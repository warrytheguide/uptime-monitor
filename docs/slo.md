# SLI / SLO

A mérőszámokat az API `/metrics` végpontja adja az adatbázisból, így több replika mellett is helyes
([ADR 006](adr/006-metrics-from-db.md)). Az ablak 7 nap (a helyi Prometheus megőrzése 15 nap; éles rendszerben
28–30 nap lenne).

| # | SLI | SLO | Mérés (PromQL) |
|---|---|---|---|
| 1 | Ütemezési pontosság: az idő hányad részében van az ellenőrzések késése 30 s alatt | 99% | `avg_over_time(uptime:check_lag_ok[7d])` |
| 2 | API elérhetőség (Prometheus eléri a `/metrics`-et, ami az adatbázist is használja) | 99,5% | `avg_over_time(uptime:api_available[7d])` |
| 3 | Értesítések kézbesítési aránya (nem lett feladva) | 99% | `uptime:notification_delivery_ratio` |

Hibakeret: az 1. SLO-nál 7 nap alatt kb. 100 perc megengedett késés, a 2. SLO-nál kb. 50 perc kiesés.

## Mért értékek (2026-12-11, `evidence/collected-20261211-2023.txt`)

| Mérőszám | staging | prod |
|---|---|---|
| `uptime:check_lag_ok` (pillanatnyi) | 1 | 1 |
| `uptime:api_available` (pillanatnyi) | 1 | 1 |
| `avg_over_time(uptime:api_available[1h])` | 1 | 0,126 |
| ellenőrzések (ok / hiba) a stagingen | 3864 / 2288 | – |
| ütemezési késés | 0 s | 0 s |
| `uptime:notification_delivery_ratio` | NaN | NaN |

Értelmezés:
- A prod órás átlaga alacsony, mert a prod csak nem sokkal a mérés előtt kapta az első kiadását (előtte a podok
  nem futottak, így a Prometheus nem érte el az API-t). Emiatt az `UptimeAvailabilityFastBurn` riasztás a méréskor
  még tüzelt a prodra, az `UptimeApiDown` viszont már megszűnt. A hibakeret-égési riasztás a definíciója szerint
  késve szűnik meg, amíg az órás ablak helyre nem áll. Ez a riasztás működését igazolja, nem hiba.
- A stagingen a nagy hibaszám szándékos: az `always-500` teszt monitor mindig hibát ad.
- A kézbesítési arány `NaN`, mert sem sikeres, sem feladott értesítés nem volt (webhook nincs beállítva).
- A 7 napos SLO-értékek értelmes kiértékeléséhez 7 napnyi adat kellene; a rendszer a mérés idején órákig futott.

## Riasztások (`deploy/monitoring/extras/slo-rules.yaml`)

| Riasztás | Feltétel | Mit jelent |
|---|---|---|
| UptimeWorkerStalled | késés > 60 s, 2 percig | a worker nem fut vagy elakadt |
| UptimeApiDown | az API nem elérhető, 2 percig | API/adatbázis hiba |
| UptimeAvailabilityFastBurn | a hibakeret 14,4-szeres sebességgel fogy 1 órán át | gyors égés (súlyos kiesés) |
| UptimeNotificationsFailing | 30 percen belül feladott értesítés | a webhook tartósan hibás |
| UptimeNotificationBacklog | > 10 függő értesítés, 10 percig | torlódás |

Megfigyelt működés: a prod kiadása előtt az `UptimeApiDown`, a `TargetDown` és több `KubePodNotReady` riasztás
tüzelt a prodra; a kiadás után az `UptimeApiDown` megszűnt (`evidence/collected-*.txt`, a Prometheus szakasz).

## Dashboard és naplók

Grafana: „Uptime monitor" (monitorok állapota, késés, ellenőrzések, értesítések, SLO-értékek, naplók).
Naplók: strukturált JSON, a Promtail gyűjti, a Loki tárolja; lekérdezés: `{namespace="uptime-staging"} | json`.
Példa a naplóra: `{"level": "INFO", "logger": "worker", "msg": "check done", "monitor_id": 2, "ok": false, "event": null}`;
az incidens nyitását az `"event": "down"` mező jelzi.
