# Kiadáskezelés, környezetek, visszaállítás

## Elv: a Git az egyetlen igazság

Senki sem telepít kézzel. A kívánt állapot a `deploy/` könyvtárban van; az Argo CD ezt hozza létre és
tartja fenn (`selfHeal`: a kézi módosítást visszaírja, `prune`: a törölt erőforrást eltávolítja).

## Környezetek

| | staging | prod |
|---|---|---|
| névtér | `uptime-staging` | `uptime-prod` |
| replikák (api / worker) | 1 / 1 | 2 / 2 |
| mi váltja ki a változást | CI commit minden `main` push után | összefésült PR a `promote-to-prod` workflowból |
| titkok | külön, saját SealedSecret | külön, saját SealedSecret |

## Kiadás lépései

1. PR a `main` ágra → CI: lint, tesztek, manifest-ellenőrzés, gitleaks, image build, Trivy, SBOM.
2. Összefésülés után a CI feltölti az image-et (`sha-<7 karakter>`), és átírja a staging overlay `newTag` sorát.
3. Az Argo CD (legfeljebb ~3 percen belül) szinkronizál; a RollingUpdate `maxUnavailable: 0` miatt a régi pod
   addig fut, amíg az új nem `Ready`.
4. Staging ellenőrzés után: Actions → **promote-to-prod** → a kipróbált tag megadása → megnyílik egy PR.
5. A PR jóváhagyása és összefésülése után az Argo CD kiadja prodra.

## Visszaállítás (rollback)

A rollback is Git-művelet: `git revert <a kiadást tartalmazó commit>` + push (prodnál PR). Az Argo CD az előző
állapotot állítja vissza, nem kell kézzel semmihez nyúlni.

Hibás kiadás esetén a `readinessProbe` megakadályozza, hogy a hibás pod forgalmat kapjon, a régi pod tovább
szolgál. Kipróbálás menete és eredménye: [recovery.md](recovery.md).

## Adatbázis-séma és verzióváltás

A migrációk csak bővítők (új tábla/oszlop, nincs törlés vagy átnevezés egy kiadáson belül). Így az előző image
verzió a már migrált sémával is működik, tehát a kód visszavonása adatvesztés nélkül lehetséges. Törő változáshoz
két kiadás kell (bővítés, majd a régi eltávolítása).
