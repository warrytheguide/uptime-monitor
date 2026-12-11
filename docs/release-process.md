# Kiadáskezelés, környezetek, visszaállítás

## Elv: a Git az egyetlen igazság

Senki sem telepít kézzel. A kívánt állapot a `deploy/` könyvtárban van; az Argo CD ezt hozza létre és tartja fenn
(`selfHeal`: a kézi módosítást visszaírja, `prune`: a törölt erőforrást eltávolítja). A rendszer alkalmazásai
„app of apps" mintával jönnek létre: az egyetlen kézzel kiadott objektum a `root` alkalmazás.

## Környezetek

| | staging | prod |
|---|---|---|
| névtér | `uptime-staging` | `uptime-prod` |
| replikák (api / worker) | 1 / 1 | 2 / 2 |
| mi váltja ki a változást | CI commit minden `main` push után | összefésült PR a `promote-to-prod` workflowból |
| titkok | külön, saját SealedSecret | külön, saját SealedSecret |
| cím | http://staging.localtest.me:8080 | http://prod.localtest.me:8080 |

## Kiadás lépései

1. PR vagy push a `main` ágra → CI: lint, tesztek, manifest-ellenőrzés (kubeconform), gitleaks, image build, Trivy, SBOM.
2. A `main` ágon a CI feltölti az image-et (`sha-<7 karakter>`), és átírja a staging overlay `newTag` sorát egy
   `staging: deploy sha-… [skip ci]` commitban. Ezért push előtt mindig `git pull --rebase` kell.
3. Az Argo CD (legfeljebb ~3 percen belül, vagy `refresh` annotációval azonnal) szinkronizál; a RollingUpdate
   `maxUnavailable: 0` miatt a régi pod addig fut, amíg az új nem `Ready`.
4. Staging ellenőrzés után: Actions → **promote-to-prod** → a kipróbált tag megadása → megnyílik egy PR a prod címke
   átírásával.
5. A PR ellenőrzéseit a GitHub nem indítja el magától (bot hozta létre): a PR oldalán a **Approve workflows to run**
   gombot kell megnyomni. Ezután az ellenőrzések lefutnak (az image-et ilyenkor nem tölti fel).
6. A zöld ellenőrzések és a jóváhagyás után az összefésülés kiadja a prodot az Argo CD-vel. Az összefésülés új CI
   futást és a staging címke frissítését is elindítja.

A legutóbbi kiadás: a `promote/sha-b8390c8` ág (PR #12), a prod ezután `sha-b8390c8` címkével futott, az
`/healthz` az új verziót mutatta (`evidence/prod-check-*.txt`).

## Visszavonás (rollback)

A rollback is Git-művelet: `git revert <a kiadást tartalmazó commit>` + push (prodnál PR). Az Argo CD az előző
állapotot állítja vissza. Hibás kiadás esetén a `readinessProbe` és a `maxUnavailable: 0` megakadályozza, hogy a
hibás pod forgalmat kapjon, a régi pod tovább szolgál. Kipróbálás és mért eredmény: [recovery.md](recovery.md), B próba.

A próbák commitjaiban a `[skip ci]` jelzés szándékos: ne induljon új build, ami felülírná a szándékosan elrontott
címkét.

## Adatbázis-séma és verzióváltás

A migrációk csak bővítők (új tábla/oszlop, nincs törlés vagy átnevezés egy kiadáson belül). Így az előző image
verzió a már migrált sémával is működik, tehát a kód visszavonása adatvesztés nélkül lehetséges. Törő változáshoz
két kiadás kell (bővítés, majd a régi eltávolítása). A migráció init konténerként fut minden podban, az advisory
lock miatt párhuzamosan is biztonságos.
