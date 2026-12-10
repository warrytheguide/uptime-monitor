# Üzemeltetési kézikönyv

## Egyszeri előkészítés (Windows + WSL2)

Minden parancsot a WSL2 Ubuntu terminálban futtass, a Docker Desktopban legyen bekapcsolva a „WSL integration”.
Szükséges: `docker`, `kubectl`, `k3d`, `tofu` (OpenTofu), `kubeseal`, `make`, `openssl`, `envsubst` (`gettext-base`).
A telepítési módokat az eszközök hivatalos oldalán találod; a verziók nem kritikusak.

## Első üzembe helyezés

1. GitHubon hozz létre egy **publikus** `uptime-monitor` repót (`warrytheguide/uptime-monitor`), és engedélyezd:
   Settings → Actions → General → Workflow permissions → „Read and write” + „Allow GitHub Actions to create pull requests”.
2. `make cluster` majd `make platform` (Argo CD, Sealed Secrets).
3. `make seal`; opcionálisan `WEBHOOK_URL=<discord webhook> make seal`. Commitold a két `sealed-secret.yaml`-t.
4. `git push` → a CI lefut, a `main` push után feltölti az image-et. A GHCR csomagot állítsd **publikusra**
   (GitHub → Packages → uptime-monitor → Package settings → Change visibility), különben a fürt nem tudja letölteni.
5. Várd meg a „staging: deploy sha-…” commitot, majd `make root`.
6. Prod: Actions → promote-to-prod → a staging tag → PR összefésülése.

## Hibaelhárítás

### API nem elérhető
`kubectl -n uptime-<env> get pods`; `kubectl -n uptime-<env> logs deploy/uptime-api`; `/readyz` 503 → adatbázis
hiba: `kubectl -n uptime-<env> get pods -l app.kubernetes.io/name=db`.

### Worker nem ellenőriz
`kubectl -n uptime-<env> logs deploy/uptime-worker`; a Grafana „Ütemezési késés” panelje; újraindítás:
`kubectl -n uptime-<env> rollout restart deploy/uptime-worker` (biztonságos: a lease lejár, a munka újra kiosztódik).

### Értesítések nem mennek ki
A naplóban `notification failed`; ellenőrizd a `WEBHOOK_URL` értékét. A feladott (`failed_at`) értesítések kézzel
újraindíthatók: `UPDATE notifications SET failed_at=NULL, attempts=0, next_attempt_at=now() WHERE failed_at IS NOT NULL;`

### Pod `ImagePullBackOff`
A GHCR csomag nem publikus, vagy a tag nem létezik (`newTag: unset` jelenti, hogy még nem volt kiadás).

### Argo CD „OutOfSync / Degraded”
`kubectl -n argocd port-forward svc/argocd-server 8081:80`, a felületen a hibás erőforrás eseményei.
Az admin jelszó: `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d`.
