# STATE.md — `dichiara-check`

Stato corrente al **2026-06-20**.

## Dov'è il progetto
**Fase 1 (MVP) completata e funzionante end-to-end.** Ingest → crawl educato → scoring 3-stati → SQLite → API FastAPI + pagina pubblica single-ente + export batch CSV/JSON. Suite test verde (41 passed). Non ancora sotto git.

## Cosa funziona (verificato)
- **ingest**: scarica/carica `SCUANAGRAFESTAT`, filtra `IndicazioneSedeDirettivo=SI`, normalizza URL, upsert in SQLite. Reale: **7.476** sedi-direttivo, **6.463** con sito (fill-rate **86,4%**).
- **crawler**: async httpx, robots via `protego`, delay per-host, retry/backoff, UA con contatto.
- **scorer**: red / green / unknown (mai rosso su irraggiungibile).
- **API**: `/` (ricerca), `/school/{code}` (card semaforo), `/api/search`, `/api/check/{code}`, `/api/stats`, `/api/export?fmt=csv|json`, `/healthz`.
- **Validazione reale**: fixture `I.C. Albaro` → 🟢 con dichiarazione+obiettivi esatti; mini-batch da 40 → 26🟢 / 2🔴 / 12⚪; un 🔴 reale (`icsantibivona`) verificato e congelato come fixture.

## Numeri di recon chiusi (erano "da verificare al primo colpo")
- CSV: separatore `,`, UTF-8, CRLF. ✅
- Fill-rate `SitoWebScuola`: **86,4%**. ✅
- Pagina AgID `form.agid.gov.it/view/<uuid>`: **SPA SvelteKit, JS-rendered** → Fase 2 costa headless/API (FAILURES F-004). ✅
- robots.txt scuole: template PA `Allow: /$` + `Disallow: /` → serve `protego`, non stdlib (FAILURES F-003). ✅

## Cosa NON c'è ancora (e va bene così per l'MVP)
- **Giallo/verde Fase 2**: seguire il link, parsare stato di conformità + data ultima revisione + obiettivi (scadenza 31/3). Bloccato dalla SPA AgID (F-004): serve Playwright o l'API di catalogo.
- **Scheduler** per ri-run periodici (APScheduler). L'infrastruttura cache c'è (`skip_fresh` + TTL); manca il job.
- **Batch completo** sui ~6.500 siti: mai lanciato (guardrail — serve `crawl --all` esplicito e un giro graduale).
- **Outreach/cold engine**: Fase 3, FUORI da questo repo.

## Come far girare
```bash
.venv/bin/python -m app.cli ingest --no-download --csv data/scuanagrafestat.csv   # carica universo
.venv/bin/python -m app.cli crawl --limit 50                                       # crawl campione
.venv/bin/python -m app.cli check "I.C. Albaro"                                    # singolo ente
.venv/bin/python -m app.cli stats
.venv/bin/uvicorn app.main:app --reload                                            # web UI su :8000
.venv/bin/python -m pytest                                                         # suite (41 test)
```

## Suite verde
`.venv/bin/python -m pytest` → **41 passed**. Rete sempre mockata (respx); nessuna chiamata esterna reale nei test.
