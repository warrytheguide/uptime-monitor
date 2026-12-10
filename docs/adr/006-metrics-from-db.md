# ADR 006: A metrikák az adatbázisból készülnek

**Döntés:** az API `/metrics` végpontja lekérdezésekkel számolja a mérőszámokat, nem folyamatonkénti számlálókból.

**Indok:** gunicorn több folyamattal és több replikával a folyamaton belüli számlálók összeegyeztetése bonyolult;
az adatbázis az igazság, és az SLI-k (késés, függő értesítések) amúgy is ott élnek.

**Következmény:** minden scrape néhány gyors lekérdezést jelent; az alkalmazás kérésszintű metrikái (késés,
státuszkódok) nincsenek. Ha ez kell, az ingress metrikáiból vagy egy middleware-ből pótolható.
