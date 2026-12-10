# ADR 002: Transactional outbox az értesítésekhez

**Döntés:** az incidens és az értesítési feladat egy tranzakcióban jön létre; a küldés külön lépés,
exponenciális várakozással és véges számú próbálkozással.

**Indok:** ha a webhook nem elérhető vagy a worker küldés közben leáll, az értesítés nem vész el.

**Következmény:** ritkán kétszer is kimehet ugyanaz az üzenet. Ez elfogadható; az elveszett
riasztás nem lenne az.
