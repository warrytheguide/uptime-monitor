# ADR 007: OpenTofu csak a platform indításához

**Döntés:** OpenTofu telepíti az Argo CD-t és a Sealed Secrets-et; a fürt leírása a `k3d/cluster.yaml`; minden más Gitből,
az Argo CD-vel jön létre.

**Indok:** a „tyúk-tojás” problémát (a GitOps eszközt nem lehet GitOpsszal telepíteni) kell megoldani, de a
két rendszer kettős kezelését (Tofu és Argo is ugyanazt) kerülni kell.

**Következmény:** a Tofu állapotfájl helyi és nincs verziókezelve (`.gitignore`); a platform bármikor újraépíthető.
