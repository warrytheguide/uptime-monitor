# Bizonyítékok

Szöveges bizonyítékok, mind valódi parancskimenet. Képernyőképet nem használunk.

| Mit bizonyít | Fájl | Előállítás |
|---|---|---|
| Helyi működés (3 folyamat, naplók) | `local-worker.log`, `local-tests.log` | `docker compose logs worker`, `make test` |
| CI futások, jobok, artifactok; GitOps állapot; metrikák, SLI-k, riasztások, strukturált naplók | `collected-<dátum>.txt` | `scripts/collect-evidence.sh` |
| Adatbázis-helyreállítási próba | `recovery-drill-<dátum>.log` | `scripts/recovery-drill.sh staging \| tee docs/evidence/recovery-drill-$(date +%Y%m%d-%H%M).log` |
| Hibás kiadás visszavonása | `rollback-<dátum>.txt` | docs/recovery.md, B próba, a parancsok kimenetével |
| Sérülékenységi jelentés, SBOM | GitHub Actions artifactok (`security-reports`, `sbom.spdx.json`) | a CI minden futásán automatikusan |
