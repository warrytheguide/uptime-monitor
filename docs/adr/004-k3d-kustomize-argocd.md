# ADR 004: k3d + Kustomize + Argo CD, két névtér egy fürtben

**Döntés:** helyi k3d fürt, Kustomize base/overlay a környezetekhez, Argo CD a GitOps megvalósításához.

**Indok:** Docker Compose nem ad deklaratív környezeteket, rollbacket és GitOps-ot. A k3d egy gépen fut. A Kustomize
sablonnyelv nélkül elég a staging/prod eltérésekhez (tag, replikaszám, hoszt). Helm csak külső csomagoknál kell.

**Alternatíva:** Flux (hasonló képesség); azért Argo CD, mert a felülete segít a hibák megértésében.

**Következmény:** a staging és a prod ugyanazon a fürtön van (nincs hardveres elkülönítés); NetworkPolicy és
névterek választják el. Éles rendszerben külön fürt kellene.
