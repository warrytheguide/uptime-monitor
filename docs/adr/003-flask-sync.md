# ADR 003: Szinkron Python (Flask) API és worker

**Döntés:** Flask + gunicorn, szinkron worker, egyszerre egy ellenőrzés példányonként.

**Indok:** egyszerű, jól tesztelhető; a párhuzamosság a worker példányszámával növelhető.

**Következmény:** lassú célpontok késleltethetik a többit (legfeljebb az időkorlátig). Az ütemezési
késést érdemes metrikaként mérni és SLO-t rendelni hozzá.
