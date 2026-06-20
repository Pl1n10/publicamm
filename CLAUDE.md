# CLAUDE.md — `dichiara-check`

Manuale operativo per l'agente. Leggi anche: `SPEC.md` (cosa/perché in dettaglio), `FAILURES.md` (vicoli ciechi già scartati — **NON** riproporli), `FIXTURES.md` (dati e casi di test reali).

## Cos'è
Checker della **presenza della dichiarazione di accessibilità** (Legge Stanca / AgID) per le scuole statali italiane. Dato un istituto, dice se sul suo sito è pubblicato il link alla dichiarazione AgID: 🔴 assente / 🟢 presente / ⚪ indeterminato. È il motore comune di tre canali futuri (tool gratis, inbound, outreach) — ma **qui si costruisce solo il checker**.

## Stack
- Python, **FastAPI** + **SQLite**.
- Crawler: **httpx** (async) + parser HTML **selectolax** (o BeautifulSoup).
- Frontend: minimale, una pagina single-ente di check. Niente framework pesante.
- Tieni `requirements.txt` aggiornato.

## Convenzioni
- **Codice, nomi, identificatori, commenti: in inglese.** Documentazione di progetto in italiano.
- Test con `pytest`. Ogni componente coi suoi test; usa le fixture reali di `FIXTURES.md`.
- Crea e mantieni il set doc: `DECISIONS.md` (ADR numerati), `STATE.md` (stato corrente), `HANDOFF.md` (per riprendere tra sessioni). `FAILURES.md` è già seminato: **aggiungi, non sovrascrivere**.

## Decisioni già prese (NON rimetterle in discussione)
1. **Crawl-primario.** L'open data AgID è aggregato per regione, non per ente → niente scorciatoia. L'unico modo per sapere se una scuola è in regola è crawlare il footer del suo sito. (Vedi FAILURES F-001/F-002.)
2. **Filtro sede-direttivo.** Si lavora sugli istituti principali (`IndicazioneSedeDirettivo = SI` nel dataset MIUR), ~8.000, non sui ~40.000 plessi. Sono quelli con sito proprio e che depositano la dichiarazione.
3. **MVP = solo rilevamento 🔴.** Presenza/assenza del link nel footer. Giallo/verde (freschezza, stato di conformità, obiettivi) è fase 2.
4. **NON è uno scanner WCAG.** Verifica solo *presenza/pubblicazione della dichiarazione*. Non valuta l'accessibilità reale del sito, e non va esteso in quella direzione: è proprio il confine che tiene il tool sempre corretto e senza rischio reputazionale.

## Ordine di build
**Fase 1 — MVP (questo):**
1. `ingest`: scarica il CSV MIUR `SCUANAGRAFESTAT` (URL in FIXTURES), filtra `IndicazioneSedeDirettivo = SI`, normalizza in SQLite (`code, denominazione, comune, provincia, regione, grado, email, pec, sito_url`).
2. `crawler`: per ogni istituto con `sito_url`, fetch della home, cerca nel footer un link che matcha `form.agid.gov.it/view/<uuid>`. Educato (vedi Guardrail).
3. `scorer`: 🔴 nessun link / 🟢 link presente / ⚪ sito assente o irraggiungibile.
4. `store + API`: SQLite; endpoint per la pagina single-ente (ricerca per codice o nome → card col semaforo + "cosa manca") e per l'export batch (CSV/JSON).

**Fase 2 (dopo):** seguire il link, parsare stato di conformità + data ultima revisione → giallo/verde; check obiettivi (link separato, scadenza 31/3). Dipende dalla parsabilità della pagina (vedi DA VERIFICARE).

**Fase 3 (FUORI da questo repo):** outreach/cold engine. **Non** implementarla qui.

## Guardrail
**Crawl educato (obbligatorio):**
- Rispetta `robots.txt`.
- Concorrenza limitata (parti basso, ~5-8 host in parallelo), delay per host, timeout + retry con backoff.
- **User-Agent identificante** con un contatto.
- **Cache** dei risultati; non ri-crawlare senza motivo.
- Primi giri: **dry-run / campione piccolo / cap duro**. Non lanciare su tutti gli ~8.000 al primo colpo.
- Sito irraggiungibile/timeout → ⚪ `indeterminato`, **mai** 🔴 (no false accuse).

**Scope:** vedi Decisione 4. Se ti viene voglia di aggiungere scansioni WCAG, fermati.

## Definition of done (MVP)
- Dato un istituto (per codice o nome): ritorna classificazione + evidenza (URL controllato, link trovato/non trovato).
- Batch sull'intero set sede-direttivo, risultati in SQLite + export.
- Pagina single-ente che rende il risultato in modo leggibile.

## Da verificare al primo colpo
- Separatore/encoding del CSV `SCUANAGRAFESTAT` (storicamente il MIUR ha usato `|` su vecchi file; il portale nuovo di solito `,` — controlla).
- Fill-rate di `SitoWebScuola` (quante righe sede-direttivo hanno l'URL non vuoto).
- La pagina `form.agid.gov.it/view/<uuid>` è HTML statico o JS-rendered? (Decide il costo della fase 2.)
- `robots.txt` / ToS dei siti scuola.
