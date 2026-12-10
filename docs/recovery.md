# Megbízhatóság és helyreállítás

## Védekezések

| Hiba | Védelem | Bizonyíték |
|---|---|---|
| worker leáll ellenőrzés közben | lease lejárata után másik worker átveszi; elavult eredményt nem ír | `test_crashed_worker_lease_expires...` |
| webhook nem elérhető | outbox + exponenciális újrapróbálás, sorrendtartás, véges számú kísérlet | `test_webhook_failure_is_retried_in_order` |
| hibás kiadás | readiness probe + `maxUnavailable: 0`, Git revert | lenti próba B |
| adatvesztés | óránkénti `pg_dump`, visszaállító Job | lenti próba A |
| fürt elvesztése | a teljes állapot Gitben van; a titkokhoz a Sealed Secrets kulcs mentése kell | lenti C |

Célok (helyi rendszerre, becsült): **RPO** legfeljebb 1 óra (a mentési ütemezés), **RTO** az adatrétegre az A próba
mért értéke.

## A. Adatbázis-helyreállítási próba

```sh
scripts/recovery-drill.sh staging | tee docs/evidence/recovery-drill-$(date +%Y%m%d-%H%M).log
```

A script: adatokat hoz létre → mentést készít → törli az adatokat → visszaállít → ellenőrzi a darabszámot, és kiírja
az időket. A kimenet a bizonyíték; az eredményt ide kell beírni:

| Dátum | Környezet | Mentés ideje | Visszaállítás ideje | Eredmény |
|---|---|---|---|---|
| _(a próba után töltendő)_ | | | | |

## B. Hibás kiadás visszavonása

1. Rontsd el a stagingot: állítsd a `deploy/overlays/staging/kustomization.yaml` `newTag` értékét nem létező
   címkére (`sha-0000000`), commit, push.
2. Figyeld: `kubectl -n uptime-staging get pods -w` → az új pod `ImagePullBackOff`, a régi tovább fut, az
   `https://staging.localtest.me:8080/healthz` válaszol.
3. Állítsd vissza: `git revert HEAD && git push`. Az Argo CD helyreállítja az állapotot.
4. Jegyezd fel az időket és a képernyőképeket az `evidence/` mappába.

## C. Fürt újraépítése

1. **Előre**, egyszer: `kubectl -n sealed-secrets get secret -l sealedsecrets.bitnami.com/sealed-secrets-key -o yaml > sealing-key.yaml`,
   és tedd biztonságos helyre a repón **kívül** (jelszókezelő).
2. Fürt törlése: `make cluster-down`. Újraépítés: `make cluster platform`, majd a mentett kulcs visszatöltése
   (`kubectl apply -f sealing-key.yaml`, utána a sealed-secrets pod újraindítása), `make root`.
3. Az Argo CD a Gitből mindent újra létrehoz; az adatokat az A szerinti visszaállítással lehet visszahozni,
   ha a mentési fájl megvan.
