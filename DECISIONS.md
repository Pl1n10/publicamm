# DECISIONS.md — `dichiara-check`

ADR numerati. Le decisioni "di prodotto" già fissate stanno in `CLAUDE.md` (crawl-primario, filtro sede-direttivo, MVP solo rosso, non-è-uno-scanner-WCAG): qui le decisioni **tecniche** prese durante il build.

## ADR-001 — Stack: FastAPI + SQLite + httpx + selectolax
**Stato:** accettata.
Coerente con CLAUDE.md e con lo stack ricorrente. SQLite singolo file (`data/dichiara.db`, WAL) basta e avanza per ~7.500 righe + risultati. Niente Postgres finché non serve concorrenza in scrittura reale. Crawler async con `httpx` + parsing con `selectolax` (più veloce di BeautifulSoup, lxml-backed).

## ADR-002 — Parser robots.txt: `protego`, non `urllib.robotparser`
**Stato:** accettata. Vedi **FAILURES F-003**.
Lo stdlib `robotparser` non gestisce l'anchor `$` né la regola longest-match e bloccherebbe la home del template PA-digital (`Allow: /$` + `Disallow: /`) usato da quasi tutte le scuole. `protego` (parser di Scrapy) è spec-compliant. Fail-open se robots.txt è 404/irraggiungibile.

## ADR-003 — Schema dati: due tabelle (`schools` + `check_results`)
**Stato:** accettata.
`schools` = universo MIUR (immutabile tra un ingest e l'altro), `check_results` = ultimo esito del crawl, 1:1 per `code`. Upsert idempotente su entrambe. L'`evidence` è un blob JSON (URL controllati, link trovati, errore, http_status) per audit/debug senza esplodere lo schema.

## ADR-004 — Classificazione MVP a 3 stati (red / green / unknown)
**Stato:** accettata. Il giallo è Fase 2.
- `green`: trovato ≥1 link `form.agid.gov.it/view/<uuid>` nel footer (o, in fallback, nel resto della pagina).
- `red`: sito raggiungibile e parsato, **nessun** link.
- `unknown`: nessun `sito_url`, oppure sito irraggiungibile/timeout, oppure robots-disallow. **Mai rosso su irraggiungibilità** (no false accuse — guardrail).
Il codice tiene già `yellow` come valore possibile in modo da non dover rifare lo schema in Fase 2.

## ADR-005 — Match footer-first con fallback all'intera pagina
**Stato:** accettata.
La norma vuole il link nel `<footer>`, e lì lo cerchiamo per primo. Ma molti template rendono il footer in modi non standard; un link `form.agid.gov.it/view/<uuid>` **ovunque** nella pagina prova comunque che la dichiarazione è pubblicata e linkata. Il rischio di falso positivo è nullo (è un URL specifico AgID). Quindi: footer-first, fallback a tutta la pagina.

## ADR-006 — Identificazione dichiarazione vs obiettivi: posizionale (provvisorio)
**Stato:** accettata con riserva.
Entrambi sono link `/view/<uuid>` distinti. Per l'MVP: primo link = dichiarazione, secondo = obiettivi. Distinguerli con certezza richiede di **seguire** il link (Fase 2). Per il semaforo MVP (presenza) è irrilevante: basta che ce ne sia ≥1.

## ADR-007 — Crawl educato: cap di default + cache TTL + UA con contatto
**Stato:** accettata. Guardrail CLAUDE.md.
Concorrenza 6, delay 1s/host, timeout 20s, 2 retry con backoff esponenziale, UA che porta una mail di contatto. La CLI **rifiuta** di crawlare tutto senza `--all` esplicito; default `--limit 50`. Cache TTL 14 giorni: `skip_fresh` salta gli enti già verificati di recente. Tutto override-abile via env (`app/config.py`).

## ADR-008 — Fonte universo: CSV MIUR `SCUANAGRAFESTAT`, separatore `,`, UTF-8
**Stato:** verificata sul file reale (a.s. 2025/26).
Separatore virgola (non `|`), encoding UTF-8, EOL CRLF. Header in MAIUSCOLO senza separatori (es. `CODICESCUOLA`, `SITOWEBSCUOLA`). Placeholder di vuoto = stringa `"Non Disponibile"`. **Fill-rate `SitoWebScuola` misurato: 86,4%** (6.463 / 7.476 sedi-direttivo). URL spesso malformati (`https//`, domini nudi, `.gov.it` legacy) → normalizzazione in `app/url_utils.py`. Esclude TN/BZ/AO (sistemi provinciali propri).
