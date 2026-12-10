# AI-támogatott munkafolyamat

Eszköz: Claude (Anthropic).

## Napló

| Dátum | Mit készített az AI | Ellenőrzés | Eredmény / javítás |
|---|---|---|---|
| 2026-12-08 | Projektterv, technológiai javaslat | hallgatói jóváhagyás | elfogadva |
| 2026-12-08 | Alkalmazás, tesztek, Compose, dokumentáció váz | AI sandbox: 25 teszt valódi PostgreSQL 16-on, ruff, végponttól végpontig hibapróba | átment; korlát: a `psycopg` csomag helyett ideiglenes libpq-helyettesítővel, Docker és gunicorn nélkül |

| 2026-12-09 | Metrikák, CI/CD, Kubernetes, Argo CD, OpenTofu, monitoring, dokumentáció | YAML szintaxis és a JSON ellenőrizve, 27 teszt zöld; a Kubernetes/Argo/CI/Tofu részek **nem futottak** (nincs Docker/hálózat az AI környezetében) | a saját futtatás során kell kiderülnie, mi hibás |

## Az AI munkájának ismert gyengeségei ebben a projektben

- A Helm chart verziókat (Argo CD 7.6.12, Sealed Secrets 2.16.1, kube-prometheus-stack 65.1.1, loki-stack 2.10.2)
  és a GitHub Action verziókat az AI emlékezetből adta meg; ellenőrizni kell, hogy léteznek-e. Ha a `tofu apply` vagy
  a CI hibát jelez, a verziót kell javítani.
- A Loki-stack chart elavult (deprecated), de demóra működik.
- Az AI által írt biztonsági beállításokat (securityContext, NetworkPolicy) a Trivy `config` jelentés független
  szemmel is ellenőrzi.

## Saját ellenőrzés (a hallgató tölti ki a tényleges tapasztalatai alapján)

- `make up`, `make test` a saját gépen:
- A három folyamat kipróbálása:
- Átnézett kódrészek és észrevételek:
- Talált hibák és javításuk:
