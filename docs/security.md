# Biztonság, artifactkezelés, titkok

| Terület | Megoldás | Hol látszik |
|---|---|---|
| Titokkeresés | gitleaks a teljes Git-történeten | CI `secrets` job |
| Függőség- és image-sérülékenység | Trivy az image-en, a javítható HIGH/CRITICAL találat megbuktatja a buildet | CI `image` job, `security-reports` artifact |
| Konfigurációs hibák | Trivy `config` (Dockerfile, manifestek), csak jelentés | `security-reports` artifact |
| SBOM | Syft (anchore/sbom-action), SPDX JSON, minden buildhez | `sbom.spdx.json` artifact |
| Artifact-tároló | GHCR, `sha-<commit>` változtathatatlan címke; csak sikeres vizsgálat után kerül fel | GitHub Packages |
| Függőségfrissítés | Dependabot (pip, Docker, Actions) | PR-ok |
| Titkok a Gitben | Sealed Secrets: csak a fürt privát kulcsával visszafejthető titkosított fájl kerül a repóba | `deploy/overlays/*/sealed-secret.yaml` |
| Titkok helyi fejlesztéskor | `.env`, véletlen értékek, `.gitignore`-ban | `make env` |
| Futtatási jogok | nem root, `readOnlyRootFilesystem`, `drop: ALL`, seccomp `RuntimeDefault` | `deploy/base` |
| Hálózat | az adatbázist csak az alkalmazás podjai érhetik el (NetworkPolicy) | `deploy/base/networkpolicy.yaml` |
| SSRF | a figyelt URL-t validálja: csak http/https, nem publikus cím tiltva, átirányítás nincs | `monitor/targets.py`, tesztek |
| `/metrics` | az ingress nem továbbítja, csak a fürtön belül érhető el | `deploy/base/api.yaml` |

## Ismert korlátok (őszintén)

- A Sealed Secrets **privát kulcsát** menteni kell (lásd recovery.md), különben a fürt újraépítésekor a titkok
  nem fejthetők vissza.
- A GitHub Actions lépések verziócímkére vannak rögzítve, nem commit-hash-re.
- Az image-aláírás (cosign) és a Kubernetes admission policy nincs megvalósítva.
- A Grafana alapértelmezett jelszava marad; helyi gépen, csak port-forwardon át érhető el.
- A mentések ugyanabban a fürtben vannak, mint az adatbázis; éles rendszerben külső tárolóra kellene másolni.
