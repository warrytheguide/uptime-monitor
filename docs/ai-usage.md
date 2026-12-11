# AI-használat és szakmai ellenőrzés

## Mire használtam az AI-t

Az AI-asszisztens (Claude) az alkalmazás kódját, a teszteket, a Docker/Compose, CI, Kubernetes, Argo CD,
OpenTofu és megfigyelhetőségi konfigurációt, a scripteket és a dokumentáció szövegében segített. Saját gépemen
(Windows, WSL2, Docker Desktop) futtattam mindent, a hibákat az AI segítségével javítottam.

**Fontos korlát:** az AI a saját környezetében nem tudott Dockert, Kubernetest és hálózatot használni. Az alkalmazást
és a teszteket ott valódi PostgreSQL ellen futtatta (27 teszt), a telepítési fájlok viszont csak szintaxis-ellenőrzésen
mentek át. A telepítési réteg első valódi kipróbálása a gépemen történt, ezért itt derültek ki a hibák.

## Hogyan ellenőriztem

- **Futtatás:** semmit nem fogadtam el „működik" állításként: `make test` (27 sikeres teszt), a három folyamat kézi
  végigpróbálása, CI futások, `kubectl get`, Argo CD állapot, Prometheus lekérdezések (`scripts/collect-evidence.sh`).
- **Mérés a feltevések helyett:** ha az AI okot feltételezett, kértem a mérést (címkék, tesztpodok, verziók).
- **Kimenetek mentése:** minden próba kimenete a `docs/evidence/` mappában van (`recovery-drill-*`, `rollback-*`,
  `prod-check-*`, `collected-*`).
- **Forrás-ellenőrzés:** a külső verziókat és címeket (Helm chart, action címke) az AI emlékezetből adta, ezért
  ezeket hibaüzenet és webes keresés alapján javítottam.
- **Nem kapcsoltam ki védelmet:** a Trivy-kaput és a titokkeresést a hiba miatt nem kapcsoltam ki, hanem a
  hibát javítottam, vagy indokolt kivételt írtam.

## Hibanapló: mit kellett javítani

| # | Mi történt | Hogyan derült ki | Javítás |
|---|---|---|---|
| 1 | A Sealed Secrets chart tárolója (`bitnami-labs.github.io`) megszűnt, a verzió is régi volt | `make platform` 404 hiba | új tároló (`bitnami.github.io/sealed-secrets`), 2.18.6; ellenőrzés webes forrásból |
| 2 | A gitleaks a SealedSecret titkosított értékeit jelezte (téves riasztás) | CI `secrets` job piros | `.gitleaks.toml` csak ezekre a fájlokra |
| 3 | Az AI első `.gitleaks.toml` javaslata kikapcsolta volna az összes alapszabályt (`useDefault` hiányzott) | az AI saját átnézése, még a használat előtt | `[extend] useDefault = true` |
| 4 | `trivy-action@0.28.0` nem létezik: a régi címkéket egy ellátási lánc incidens után törölték | CI `image` job hiba | `@v0.36.0`; a tanulságot a [security.md](security.md) rögzíti |
| 5 | A Trivy 14 javítható HIGH sérülékenységet talált (9 Debian csomag, 5 Python csomag) | a CI naplója és a `security-reports` artifact | `apt-get upgrade` az image-ben, a futtatási image-ből `pip` eltávolítása; a CI utána zöld |
| 6 | Az Argo CD `monitoring` alkalmazása `Unknown`: a Kubernetes 1.35 új mezőjét az Argo CD v2.12 sémája nem ismeri | `ComparisonError` az alkalmazás állapotában | `ServerSideDiff=true` annotáció; az Argo CD frissítése ismert teendő |
| 7 | A mentési feladat háromszor `Connection refused` hibával bukott | helyreállítási próba időtúllépése | az új pod a NetworkPolicy miatt néhány másodpercig tiltott: mérés (10 s), majd várakozás a feladatokban |
| 8 | Az AI plusz szkriptje hibás behúzást írt a `backup.yaml` és `restore-job.yaml` fájlokba | `git diff` átnézés | újabb, reguláris kifejezéses javítás |
| 9 | A `rollback-drill.sh` leállt: „working tree not clean" (a `tee` létrehozta a kimeneti fájlt, a script `commit -a`-t használt volna) | a script első futtatása | szűkített előellenőrzés, csak a staging fájl commitolása, `--autostash` |
| 10 | A mintaparancsban szereplő `git config` helyőrzőket szó szerint lefuttattam, a commit szerzője hibás lett | a push kimenetéből | `git commit --amend --reset-author` |
| 11 | Dependabot 9 PR-t nyitott főverzió-ugrásokkal, piros ellenőrzésekkel | Pull requests fül | nem fésültem össze őket; a frissítéseket külön, tesztelve kell kezelni |

Az AI néhány kijelentése pontatlan volt (például a `grep -c pg_isready` várt értéke), ezeket a futtatás kimenete
tette nyilvánvalóvá.

## Amit az AI javasolt, és nem fogadtam el vagy nem tettem meg

- A Dependabot főverzió-frissítéseinek összefésülése (nem teszteltem őket).
- A Trivy kapu vagy a titokkeresés kikapcsolása a piros CI elkerülésére.
- Az Argo CD azonnali frissítése: a mostani verzió egy sorral kezelhető hibát okoz, a frissítés új hibaforrás, és a
  rendszer működik. Ismert korlátként dokumentált.
- A NetworkPolicy eltávolítása: a mérés után a szabály maradt, a feladatok kaptak várakozást.

## Saját ellenőrzés: amit megértettem és megtapasztaltam

- A kiadás egy PR, amely csak egy címke-sort módosít, a jóváhagyás kézi (a bot által nyitott PR ellenőrzéseit
  külön engedélyezni kellett).
- A hibás kiadás nem érte el a felhasználót: a régi pod végig kiszolgált, a visszavonás egy `git revert`.
- A biztonsági vizsgálat valódi hibát talált, nem formális: a kapu megállított egy sérülékeny image-et.
- A helyreállítási próba az első futáskor megbukott, és ez hasznosabb volt, mint egy elsőre sikeres futás: egy
  valódi megbízhatósági hibát (indulási hálózati késés) fedeztem fel, és számszerűen mértem.
- A legnehezebb részek: a hálózati szabály késésének felismerése, és a különböző eszközök verzióinak kezelése.

## Korlátok

- A fürt teljes újraépítését (C eset) nem próbáltam ki, csak leírtam.
- A Grafana és a Loki felületét a szöveges bizonyítékgyűjtés nem mutatja; a metrikák, SLI-k és riasztások
  lekérdezésekkel igazoltak.
- Az Alertmanager nem küld sehova értesítést; a riasztások a Prometheusban látszanak.
- Az AI-generált kód felülvizsgálata a tesztekre és a futtatásra épült, nem teljes soronkénti auditra.
