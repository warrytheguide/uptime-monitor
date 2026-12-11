# Megfelelés a követelményeknek

Terület, megoldás, hol látható, ismert hiányosság. A bizonyítékok a `docs/evidence/` mappában vannak, valódi
parancskimenetként (képernyőképet nem használtam).

| Terület | Megoldás | Hol nézd meg | Őszinte hiányosság |
|---|---|---|---|
| Egy főre méretezett rendszer, indokolt architektúra | API + worker + PostgreSQL, a feladatsor és az outbox is az adatbázisban | [architecture.md](architecture.md), [ADR 001–003](adr/) | nincs felhasználókezelés, egy közös API-kulcs |
| Reprodukálható helyi környezet, áttekinthető repo | Docker Compose, `make up` / `make test`, véletlen titkok `.env`-ben | [README](../README.md) | – |
| Automatizált tesztek és CI | 27 teszt (unit + valódi PostgreSQL), lint, GitHub Actions 5 job | `.github/workflows/ci.yaml`, `evidence/collected-*.txt` (CI szakasz) | nincs terheléses teszt |
| Artifactkezelés, biztonsági vizsgálat, SBOM, titkok | GHCR címke = commit, Trivy kapu, SPDX SBOM, gitleaks, Sealed Secrets | [security.md](security.md) | action-ök címkére, nem commit-hash-re rögzítve; nincs image-aláírás |
| Deklaratív telepítés, környezetek, verzióváltás, visszaállítás | Kustomize base + staging/prod, rolling update, Git-revert visszavonás | [release-process.md](release-process.md), `evidence/rollback-*.txt` | a két környezet egy fürtön van |
| CD/GitOps | Argo CD, a CI csak a Git állapotát módosítja, prodra PR-kapu | [release-process.md](release-process.md), `deploy/argocd/` | az Argo CD verziója régi (v2.12.6) |
| IaC és konfigurációkezelés | OpenTofu a platformhoz, k3d konfig, minden más Gitből | [ADR 007](adr/007-opentofu-scope.md), `infra/` | a Tofu állapot helyi, nincs távoli backend |
| Metrikák, naplózás, dashboard, SLI/SLO | `/metrics`, Prometheus, Grafana dashboard, Loki, 3 SLO, 5 riasztás | [slo.md](slo.md), `evidence/collected-*.txt` | az Alertmanager nem küld értesítést sehová; a Loki nem perzisztens |
| Megbízhatósági és helyreállítási bizonyítékok | óránkénti mentés, mért visszaállítás, visszavonási próba, több worker | [recovery.md](recovery.md), `evidence/recovery-drill-*.log` | a fürt teljes újraépítését nem próbáltam ki |
| Az AI-támogatott munkafolyamat szakmai ellenőrzése | hibanapló, ellenőrzési módszer, elutasított javaslatok | [ai-usage.md](ai-usage.md) | – |

## Dokumentált felhasználói folyamatok

1. Monitor felvétele és lekérdezése (README, 1. folyamat)
2. Leállás, incidens, értesítés, helyreállás (README, 2. folyamat)
3. **Hiba- és helyreállítási útvonal:** hibás webhook, összeomló worker (README, 3. folyamat); adatvesztés utáni
   visszaállítás és hibás kiadás visszavonása ([recovery.md](recovery.md))
