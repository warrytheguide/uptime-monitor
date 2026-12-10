# ADR 001: PostgreSQL a feladatsor, külön üzenetsor nélkül

**Döntés:** az ütemezés `FOR UPDATE SKIP LOCKED` lekérdezéssel és időkorlátos lease-zel történik.

**Indok:** a terhelés kicsi, az adatbázis amúgy is szükséges; egy Redis vagy RabbitMQ újabb
üzemeltetendő és mentendő komponens lenne.

**Következmény:** több worker is futhat, a leállt worker feladata újra kiosztódik. Nagy
monitorszámnál a lekérdezési terhelés korlát lehet, akkor érdemes újragondolni.
