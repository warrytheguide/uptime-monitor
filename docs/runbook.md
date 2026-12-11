# Üzemeltetési kézikönyv

## Egyszeri előkészítés (Windows + WSL2)

Minden parancsot a WSL2 Ubuntu terminálban futtass, a Docker Desktopban legyen bekapcsolva a „WSL integration".
A projekt a WSL saját fájlrendszerében legyen (`~/uptime-monitor`). Szükséges eszközök: `docker`, `kubectl`, `k3d`,
`tofu` (OpenTofu), `kubeseal`, `make`, `openssl`, `envsubst` (`gettext-base`), `git`.

## Első üzembe helyezés (a ténylegesen követett sorrend)

1. **Helyi próba:** `make up`, a README három folyamata, `make test`, `make down`.
2. **GitHub repó:** publikus `uptime-monitor`, üresen. Settings → Actions → General → Workflow permissions:
   „Read and write permissions" és „Allow GitHub Actions to create pull requests".
3. **Fürt és platform:** `make cluster`, `make platform` (Argo CD és Sealed Secrets telepítése OpenTofu-val).
4. **Titkok:** `make seal` (opcionálisan `WEBHOOK_URL=<discord webhook> make seal`). A két `sealed-secret.yaml`
   mehet a Gitbe. A Sealed Secrets privát kulcsának mentése a repón kívülre ([recovery.md](recovery.md), C).
5. **Push:** a CI lefut; a `main` ágon feltölti az image-et. A GHCR csomagot állítsd **publikusra** (Packages →
   uptime-monitor → Package settings → Change visibility), különben a fürt nem tudja letölteni.
6. **Átadás a Gitnek:** a „staging: deploy sha-…" commit után `git pull --rebase`, majd `make root`.
7. **Prod:** Actions → promote-to-prod → a staging tag → PR jóváhagyása (Approve workflows to run) → összefésülés.

Minden push előtt `git pull --rebase`, mert a CI a staging címke átírásához commitot tesz a `main` ágra.

## Hibaelhárítás (ténylegesen előfordult esetek is)

### `make platform`: a Sealed Secrets chart nem tölthető le (404)
A chart tárolója `bitnami-labs.github.io`-ról `bitnami.github.io` alá költözött. Az `infra/main.tf`-ben a
`repository` az új cím, a verzió 2.18.6.

### CI: `Unable to resolve action aquasecurity/trivy-action@0.28.0`
A régi tageket törölték (ellátási lánc incidens). Használd a `v0.36.0` címkét ([security.md](security.md)).

### CI: a gitleaks találatot jelez a sealed-secret fájlokra
A `.gitleaks.toml` kivétele kell, `useDefault = true` mellett.

### CI: a Trivy megbuktatja az image-et
A jelentés a naplóban (`Show vulnerability report`) és az `security-reports` artifactban van. Rendszercsomag esetén
az image újraépítése (`apt-get upgrade`), Python csomagnál a verzió emelése a `requirements.txt`-ben.

### Argo CD: `ComparisonError ... .status.terminatingReplicas: field not declared in schema`
A fürt Kubernetes 1.35-ös, az Argo CD (v2.12.6) sémája régebbi. A `monitoring` alkalmazáson az
`argocd.argoproj.io/compare-options: ServerSideDiff=true` annotáció megoldja. Hosszabb távon az Argo CD frissítendő.

### Mentés vagy visszaállítás: `Connection refused` az adatbázisra
Az újonnan indult pod az első másodpercekben a NetworkPolicy miatt tiltott lehet; a feladatok megvárják az adatbázist
([recovery.md](recovery.md)).

### `*.localtest.me` nem oldódik fel
`curl -H 'Host: staging.localtest.me' http://127.0.0.1:8080/...`

### `git push` elutasítva (`fetch first`)
A CI közben commitot tett a `main` ágra: `git pull --rebase`, majd push.

### API nem elérhető
`kubectl -n uptime-<env> get pods`; `kubectl -n uptime-<env> logs deploy/uptime-api`; `/readyz` 503 → adatbázis hiba:
`kubectl -n uptime-<env> get pods -l app.kubernetes.io/name=db`.

### Worker nem ellenőriz
`kubectl -n uptime-<env> logs deploy/uptime-worker`; a Grafana „Ütemezési késés" panelje; újraindítás:
`kubectl -n uptime-<env> rollout restart deploy/uptime-worker` (biztonságos: a lease lejár, a munka újra kiosztódik).

### Értesítések nem mennek ki
A naplóban `notification failed`; ellenőrizd a `WEBHOOK_URL` értékét. Webhook nélkül az értesítések `pending`
állapotban maradnak. A feladott (`failed_at`) értesítések kézzel újraindíthatók:
`UPDATE notifications SET failed_at=NULL, attempts=0, next_attempt_at=now() WHERE failed_at IS NOT NULL;`

### Pod `ImagePullBackOff`
A GHCR csomag nem publikus, vagy a címke nem létezik (`newTag: unset` jelenti, hogy még nem volt kiadás).

### Argo CD felület
`kubectl -n argocd port-forward svc/argocd-server 8081:80`; az admin jelszó:
`kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d`.

## Bizonyítékgyűjtés

`scripts/collect-evidence.sh` (CI, Argo CD, podok, metrikák, SLI-k, riasztások, naplók), `scripts/recovery-drill.sh`,
`scripts/rollback-drill.sh`. A kimenetek a `docs/evidence/` mappába kerülnek.
