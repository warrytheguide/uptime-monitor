# Biztonság, artifactkezelés, titkok

| Terület | Megoldás | Hol látszik |
|---|---|---|
| Titokkeresés | gitleaks, alap szabályokkal; kivétel csak a titkosított SealedSecret fájlokra | CI `secrets` job, `.gitleaks.toml` |
| Függőség- és image-sérülékenység | Trivy az image-en; a javítható HIGH/CRITICAL találat megbuktatja a buildet | CI `image` job, `security-reports` artifact |
| Konfigurációs hibák | Trivy `config` (Dockerfile, manifestek), csak jelentés | `security-reports` artifact |
| SBOM | Syft (anchore/sbom-action), SPDX JSON, minden buildhez | `sbom.spdx.json` artifact |
| Artifact-tároló | GHCR, `sha-<commit>` címke; csak sikeres vizsgálat után kerül fel | GitHub Packages |
| Függőségfrissítés | Dependabot (pip, Docker, Actions) | PR-ok |
| Titkok a Gitben | Sealed Secrets: csak a fürt privát kulcsával visszafejthető titkosított fájl kerül a repóba | `deploy/overlays/*/sealed-secret.yaml` |
| Titkok helyi fejlesztéskor | `.env`, véletlen értékek, `.gitignore`-ban | `make env` |
| Futtatási jogok | nem root, `readOnlyRootFilesystem`, `drop: ALL`, seccomp `RuntimeDefault` | `deploy/base` |
| Hálózat | az adatbázist csak az alkalmazás podjai érhetik el (NetworkPolicy) | `deploy/base/networkpolicy.yaml` |
| SSRF | a figyelt URL validálása: csak http/https, nem publikus cím tiltva, átirányítás nincs | `monitor/targets.py`, tesztek |
| `/metrics` | az ingress nem továbbítja, csak a fürtön belül érhető el | `deploy/base/api.yaml` |

## Ténylegesen megtörtént esetek

**1. A gitleaks téves riasztása.** Az első CI futásban a gitleaks a Sealed Secrets által titkosított értékeket
(`generic-api-key` szabály, magas entrópia) jelszónak vette, 4 találattal. A fájlok szándékosan vannak a Gitben,
mert csak a fürt privát kulcsával fejthetők vissza. Megoldás: `.gitleaks.toml`, amely **megtartja az alap szabályokat**
(`useDefault = true`), és csak a `deploy/overlays/*/sealed-secret.yaml` útvonalat zárja ki. A kivétel nélküli konfig
az összes alap szabályt kikapcsolta volna, ezért ez külön odafigyelést kért.

**2. A Trivy ellátási lánc incidens.** A `trivy-action@0.28.0` hivatkozás nem oldódott fel: a projekt 2026 márciusában
a régi tageket (0.0.1–0.34.2) rosszindulatú commitokra állítva találta, ezért törölte és `v` előtaggal állította
vissza őket. A CI-ban `v0.36.0` van (a legújabb kiadás). A tanulság: a címke később más tartalomra mutathat, ezért
éles környezetben a commit-hash-re rögzítés a helyes. Ez még nincs megvalósítva (lásd korlátok).

**3. A Trivy valódi találatai.** A CI blokkolta az image-et: 9 Debian-csomag (`libc`, `openssl`, `libzstd`) és 5
Python-találat (`msgpack`, `setuptools`, `urllib3` régebbi, beágyazott másolata). Az alkalmazás saját függőségei
tiszták voltak. Javítás a `Dockerfile`-ban: `apt-get upgrade` az alap image-ben, és a futtatási image-ből a `pip`
eltávolítása (futásidőben nincs rá szükség, kisebb támadási felület). A következő futás tiszta lett.
Kompromisszum: az `apt-get upgrade` miatt az image építése kevésbé reprodukálható (a csomagok a build napjától
függenek); ezt a rendszeres újraépítés és a Dependabot Docker frissítései ellensúlyozzák.

## Ismert korlátok

- A Sealed Secrets **privát kulcsát** menteni kell (lásd [recovery.md](recovery.md)), különben a fürt újraépítésekor
  a titkok nem fejthetők vissza. A kulcs mentése megtörtént, de a visszatöltést nem próbáltam ki.
- A GitHub Actions lépések verziócímkére vannak rögzítve, nem commit-hash-re (lásd a 2. esetet).
- Az Argo CD telepített verziója (v2.12.6) elmarad a jelenlegitől (v3.6.x). A frissítés az `infra/main.tf` egy sora,
  de külön kockázat, ezért most nem végeztem el.
- Az image-aláírás (cosign) és az admission policy nincs megvalósítva.
- A Grafana alapértelmezett jelszava marad; helyi gépen, csak port-forwardon át érhető el.
- A mentések ugyanabban a fürtben vannak, mint az adatbázis; éles rendszerben külső tárolóra kellene másolni.
