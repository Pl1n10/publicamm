# FAILURES.md — `dichiara-check`

Approcci provati e **scartati**. Non riproporli: già valutati e bocciati, con motivo. (Questo file esiste apposta per non ri-percorrere strade morte tra una sessione e l'altra.)

## F-001 — Costruire l'URL della dichiarazione dal codice dell'ente
**Idea:** dato il codice scuola / IPA, comporre un URL prevedibile della dichiarazione AgID e interrogarlo direttamente.
**Perché no:** il link è un **UUID casuale**, es. `https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e`. Non è derivabile da nessun identificativo dell'ente. Verificato su casi reali (vedi FIXTURES).
**Conseguenza:** l'unico modo per ottenere il link è trovarlo dove è pubblicato per legge — il **footer del sito** della scuola. Da qui il crawl-primario.

## F-002 — Usare l'open data AgID come elenco per-ente
**Idea:** scaricare l'open data del monitoraggio AgID e fare il diff (tutte le scuole) − (scuole con dichiarazione) per ottenere i 🔴 senza crawlare.
**Perché no:** i dataset AgID sono **solo aggregati per regione/categoria**, non per ente. Verificato sui file reali:
- `dichiarazioni_it.csv` → `anno, des_regione, num_enti_tot, num_enti_con_dich`
- `monitoraggio_it.csv` → `categoria_ipa, regione, num_siti, data_ultimo_monitoraggio`

Nessun codice ente, nessun elenco di *quali* enti.
**Conseguenza:** l'open data serve solo da contesto (statistiche di mercato, sanity-check sui totali), **non** per il dato per-scuola. Il per-scuola si ottiene solo col crawl.

## F-003 — Usare `urllib.robotparser` (stdlib) per il rispetto di robots.txt
**Idea:** controllare robots.txt con `urllib.robotparser.RobotFileParser`, che è in stdlib (zero dipendenze).
**Perché no:** il template "PA-digital / Scuola" (Designers Italia), usato praticamente da **tutte** le scuole, ha un robots.txt fatto così: un elenco di `Allow:` delle sezioni pubbliche, `Allow: /$` per la home, e in fondo `Disallow: /` come catch-all. `robotparser` **non onora l'anchor `$`** né la regola longest-match → considera la home **bloccata** e ritorna `can_fetch("/") = False`. Risultato: ~tutto l'universo verrebbe marcato `⚪ indeterminato (robots_disallow)` pur essendo la home **esplicitamente consentita** dal proprietario del sito.
**Verificato su:** `https://www.icalbaro.edu.it/robots.txt` (fixture positiva). curl scarica la home senza problemi; robotparser la nega.
**Conseguenza:** si usa **`protego`** (lo stesso parser di Scrapy, spec-compliant: gestisce `*`, `$` e longest-match). Vedi `app/crawler.py::RobotsCache`. Test di regressione: `tests/test_crawler.py::test_robots_allows_home_but_blocks_subpage`.

## F-004 — Parsare stato di conformità + date dalla pagina AgID via HTTP semplice (per la Fase 2)
**Idea:** seguire il link `form.agid.gov.it/view/<uuid>` e fare scraping di "stato di conformità" e "data ultima revisione" dall'HTML, per il giallo/verde della Fase 2.
**Perché no (per ora):** la pagina è una **SPA SvelteKit**. L'HTML servito è ~1,8 KB di shell vuota (`<div style="display:contents">…</div>` + bootstrap JS); i dati arrivano client-side. Nessun testo di conformità/data nel raw HTML. Config esposta nel bootstrap: backend dietro `iam.agid.gov.it` / un ELB k8s interno (`internal-k8s-monitora-…elb.amazonaws.com/rtd-mail`), non un endpoint JSON pubblico ovvio.
**Conseguenza:** la Fase 2 richiede **headless render** (Playwright, già nello stack) **oppure** reverse-engineering dell'API di catalogo AgID. Non bloccante per l'MVP, che rileva solo la **presenza** del link (Fase 1). Da chiudere prima di iniziare la Fase 2.
