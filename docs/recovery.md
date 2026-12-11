# Megbízhatóság és helyreállítás

## Védekezések

| Hiba | Védelem | Bizonyíték |
|---|---|---|
| worker leáll ellenőrzés közben | a lease lejárta után másik worker átveszi; elavult eredményt nem ír | `test_crashed_worker_lease_expires_and_stale_result_is_ignored`, helyi próba (README 3. folyamat) |
| webhook nem elérhető | outbox, exponenciális újrapróbálás, sorrendtartás, véges számú kísérlet | `test_webhook_failure_is_retried_in_order`, `evidence/local-worker.log` |
| két worker ugyanazt a feladatot venné fel | `FOR UPDATE SKIP LOCKED` és lease | `test_claimed_monitor_is_not_given_to_a_second_worker`, A4 próba |
| hibás kiadás | readiness probe, `maxUnavailable: 0`, Git-revert | B próba |
| adatvesztés | óránkénti `pg_dump`, visszaállító Job | A próba |
| fürt elvesztése | a teljes állapot Gitben van; a titkokhoz a Sealed Secrets kulcs mentése kell | C: **nem kipróbált** |

Célok (helyi rendszerre): **RPO** legfeljebb 1 óra (a mentés ütemezése), **RTO** az adatrétegre az A próba mért értéke.

## A. Adatbázis-helyreállítási próba (staging)

`scripts/recovery-drill.sh staging`: adatot hoz létre, mentést készít, törli az adatokat, visszaállít, ellenőriz.

| Dátum (UTC) | Mentés | Visszaállítás | Monitorok: előtte → katasztrófa után → visszaállítás után | Eredmény |
|---|---|---|---|---|
| 2026-12-11 12:41 | időtúllépés | – | – | **sikertelen**, lásd lent |
| 2026-12-11 12:52 | 6 s | 5 s | 6 → 0 → 6 | **OK** |

Bizonyíték: `evidence/recovery-drill-failed-before-fix.log` (az első, sikertelen futás), `evidence/recovery-drill-20261211-1352.log`.
Az óránkénti automatikus mentés is működik: a prodon és a stagingen 3-3 `db-backup-*` feladat `Completed` állapotú
(`evidence/collected-20261211-2023.txt`).

### Az első próba hibája és tanulsága

A mentő pod háromszor egymás után `Connection refused` hibával állt le, miközben az API és a worker elérte az
adatbázist. Az első feltevés (hibás címke a NetworkPolicy-ban) a címkék ellenőrzésével megdőlt. A mérés megmutatta
az okot: ugyanaz a tesztpod az első próbálkozásra `no response`, **10 másodperccel később** viszont már
`accepting connections` választ kapott. A k3s hálózati szabálymotorja az újonnan indult podot a szabály
frissítéséig tiltva tartja, a mentő pod pedig egyetlen kísérletet tett az indulás pillanatában, minden
újrapróbálás új podot jelentett. Javítás: a mentő és a visszaállító feladat előbb megvárja az adatbázist
(`pg_isready` ciklus, legfeljebb 60 s). A javítás utáni visszaállító napló mindkét állapotot mutatja
(`db:5432 - no response`, majd `accepting connections`).

## B. Hibás kiadás visszavonása (staging)

`scripts/rollback-drill.sh`: egy nem létező image címkét (`sha-0000000`) tesz a Gitbe, figyel, majd `git revert`.

| Időpont (UTC) | Állapot | Ingress `/healthz` |
|---|---|---|
| 13:02:22 | előtte: `sha-b8390c8`, 1 pod `Running` | 200 |
| 13:02:34–13:03:45 (8 mérés, 10 s közökkel) | az új pod `Init:ErrImagePull` / `Init:ImagePullBackOff`, a **régi pod `Running`** | **200 mind a 8 mérésnél** |
| 13:03:49 | `git revert` és refresh után a hibás pod `Terminating`, a címke újra `sha-b8390c8` | 200 |

Eredmény: a hibás kiadás alatt **nulla másodperc kiesés**, a visszavonás a Git `revert` commit után kb. 4 másodperc
alatt rendezte az állapotot. Bizonyíték: `evidence/rollback-*.txt`.

## C. Fürt újraépítése (nem kipróbált)

A leírt eljárás elméleti, kipróbálására nem került sor:
1. **Előre**, egyszer: `kubectl -n sealed-secrets get secret -l sealedsecrets.bitnami.com/sealed-secrets-key -o yaml > sealing-key.yaml`,
   és biztonságos helyre mentés a repón **kívül** (a mentés megtörtént).
2. Fürt törlése és újraépítése: `make cluster-down`, `make cluster platform`, a mentett kulcs visszatöltése
   (`kubectl apply -f sealing-key.yaml`, a sealed-secrets pod újraindítása), `make root`.
3. Az Argo CD a Gitből mindent újra létrehoz; az adatokat az A szerinti visszaállítással lehet visszahozni, ha a
   mentési fájl megvan (a mentések ugyanabban a fürtben vannak, ezért fürt elvesztésekor ezek is elvesznek: ez
   ismert korlát, éles rendszerben külső tárolóra kellene másolni).

## D. Több worker párhuzamosan (prod)

4 monitor 10 s intervallummal, 60 s alatt: az egyik worker pod 10, a másik 14 ellenőrzést végzett, összesen 24 =
4 × 6. Semmi sem maradt ki, és semmit sem végzett el két worker (`evidence/prod-check-*.txt`).
