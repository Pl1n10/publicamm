# HANDOFF.md — `dichiara-check`

Stato al **2026-06-20**

## Stato git
- **Git non ancora inizializzato** (scelta dell'utente: "dopo ci pensiamo"). Quando si inizializza: identità `Roberto Novara <robnovara@gmail.com>`, branch `main`, e `.gitignore` è già pronto (esclude `.venv/`, `data/`, `*.db`, `*.csv`, cache).

## Step completati (Fase 1 — MVP)
1. Recon tecnica chiusa (CSV, fill-rate, SPA AgID, robots). → `STATE.md`, `DECISIONS.md`, `FAILURES.md` F-003/F-004.
2. `ingest` — universo MIUR in SQLite, filtro sede-direttivo, normalizzazione URL.
3. `crawler` — async, robots (`protego`), throttling per-host, retry/backoff, cache.
4. `scorer` — classificazione red/green/unknown + persistenza.
5. `service` + `cli` — orchestrazione, batch con cap, ricerca, export.
6. `main` (FastAPI) + template — pagina single-ente + API + export.
7. Suite `pytest` (41 test, rete mockata) — **verde**.

## Step in corso
Nessuno. MVP chiuso e funzionante. In attesa di indicazioni utente su: (a) git init, (b) primo giro batch graduale reale, (c) avvio Fase 2.

## Step pending (in ordine)
1. **Git init + primo commit** (quando l'utente vuole). [⚠️ aspettare conferma identità/remote]
2. **Primo batch reale graduale**: `crawl --limit 200`, ispezione manuale di alcuni 🔴 e ⚪, poi salire. **Non** `--all` al primo colpo (guardrail).
3. **Scheduler** ri-run periodico (APScheduler) sfruttando `skip_fresh` + TTL.
4. **Fase 2** (giallo/verde): risolvere F-004 (Playwright headless o API catalogo AgID) → parsare stato conformità + data revisione + obiettivi (31/3). [⚠️ recon F-004 da chiudere PRIMA di scrivere codice]
5. SEO della pagina single-ente (canale inbound — vedi SPEC §9).

## Decisioni di design non ovvie
- **`protego`, non stdlib robotparser**: lo stdlib bloccherebbe la home di quasi tutte le scuole (template `Allow: /$` + `Disallow: /`). Vedi F-003. **Non tornare a robotparser.**
- **Irraggiungibile ⇒ `unknown`, mai `red`**: guardrail anti-falsa-accusa. Solo "sito raggiungibile + nessun link" è rosso.
- **Match footer-first con fallback a tutta la pagina**: un link AgID `/view/<uuid>` ovunque è prova sufficiente (ADR-005).
- **`check_same_thread=False`** sulle connessioni SQLite: FastAPI può eseguire le call DB sync su thread diversi del threadpool. Connessioni per-request short-lived + WAL → sicuro.
- **La CLI rifiuta il crawl totale senza `--all`**: guardrail esplicito contro il giro sui ~6.500 al primo colpo.

## Workflow concordato con l'utente
- Codice/nomi/commenti in **inglese**; doc di progetto in **italiano**.
- Mai chiamare API esterne reali nei test (mock con `respx`).
- Aggiornare il set `.md` (DECISIONS/STATE/HANDOFF/FAILURES) a fine step.
- Git: identità Roberto Novara, da fare quando l'utente lo dice.

## Come verificare lo stato verde
```bash
.venv/bin/python -m pytest        # 41 passed
```
(Non c'è ancora ruff/mypy configurati; opzionale aggiungerli.)

## File da leggere per riprendere il filo (in ordine)
1. `~/.claude/CLAUDE.md` (global)
2. `./CLAUDE.md` (manuale operativo progetto)
3. `./checker-dichiarazione-accessibilita-SPEC.md` (il perché)
4. `./STATE.md` + `./HANDOFF.md` (questo file)
5. `./DECISIONS.md` + `./FAILURES.md`
6. `./FIXTURES.md` (dati e casi reali)
