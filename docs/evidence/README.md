# Bizonyítékok gyűjtése

A beadáshoz ide kell tenni a valódi futások eredményeit. Egy fájl se legyen kitalált: a képernyőképek és naplók
a saját futtatásból származzanak.

| Mit | Hogyan szerezd meg | Fájlnév |
|---|---|---|
| Zöld CI futás (teszt, vizsgálatok) | GitHub Actions oldal képernyőképe, link a README-be | `ci-run.png` |
| Trivy- és SBOM-jelentés | a futás „Artifacts” részéből letöltve | `security-reports/`, `sbom.spdx.json` |
| Hibás teszt vagy blokkolt build (ha volt) | képernyőkép, a javítás commitja | `ci-failure-*.png` |
| Argo CD: staging és prod `Synced / Healthy` | képernyőkép | `argocd.png` |
| Grafana dashboard és SLO-panelek | képernyőkép leállás közben és után | `grafana-*.png` |
| Riasztás tüzelése | Prometheus → Alerts, képernyőkép (pl. a worker leállításakor) | `alert-*.png` |
| Naplók Loki-ban | Grafana Explore, `{namespace="uptime-staging"}` | `logs.png` |
| Helyreállítási próba | `scripts/recovery-drill.sh` kimenete | `recovery-drill-*.log` |
| Hibás kiadás visszavonása | `kubectl get pods -w` kimenet + a revert commit | `rollback-*.txt` |
