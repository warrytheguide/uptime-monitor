# ADR 005: Sealed Secrets a titkokhoz

**Döntés:** a titkok titkosítva kerülnek a Gitbe, a fürtben futó vezérlő fejti vissza.

**Indok:** a GitOps-hoz a titkoknak is a Gitben kell lenniük; külső titokkezelő (Vault) egy fős projekthez túl nagy.

**Alternatíva:** SOPS + age (hasonlóan egyszerű, de Argo CD-hez külön bővítmény kell).

**Kockázat:** a vezérlő privát kulcsa nélkül a titkok elvesznek, ezért a mentése a recovery.md része.
