# dichiara-check

Checker della **presenza della dichiarazione di accessibilità** (Legge Stanca / AgID)
per le scuole statali italiane. Dato un istituto, dice se sul suo sito è pubblicato
il link alla dichiarazione AgID: 🔴 assente / 🟢 presente / ⚪ indeterminato.

> Verifica solo la **pubblicazione formale** del link nel footer. **Non** è uno scanner WCAG
> e non valuta l'accessibilità reale del sito. Vedi `checker-dichiarazione-accessibilita-SPEC.md`.

## Setup
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

## Uso (CLI)
```bash
# 1. carica l'universo scuole (scarica il CSV MIUR ~13 MB la prima volta)
.venv/bin/python -m app.cli ingest

# 2. crawl di un campione (educato: cap di default 50, --all per tutto)
.venv/bin/python -m app.cli crawl --limit 50

# 3. check di un singolo istituto (per codice o nome)
.venv/bin/python -m app.cli check "I.C. Albaro"
.venv/bin/python -m app.cli check GEIC86400L --refresh

# 4. statistiche / export
.venv/bin/python -m app.cli stats
.venv/bin/python -m app.cli export --csv --out results.csv
```

## Web UI + API
```bash
.venv/bin/uvicorn app.main:app --reload    # http://127.0.0.1:8000
```
- `/` — ricerca + pagina pubblica single-ente (semaforo + "cosa manca")
- `/api/check/{code}` · `/api/search?q=` · `/api/stats` · `/api/export?fmt=csv|json` · `/healthz`

## Test
```bash
.venv/bin/python -m pytest    # 41 test, rete mockata (nessuna chiamata esterna reale)
```

## Documentazione
`CLAUDE.md` (manuale operativo agente) · `SPEC` · `DECISIONS.md` (ADR) ·
`STATE.md` · `HANDOFF.md` · `FAILURES.md` (strade morte) · `FIXTURES.md` (dati reali).
