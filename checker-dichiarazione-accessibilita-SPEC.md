# Checker Dichiarazione di Accessibilità — Spec

**Codename:** da scegliere (placeholder: `dichiara-check`)
**Ruolo:** keystone. Lo stesso motore alimenta tre canali — tool gratis, aggancio inbound, motore del cold outreach.
**Scope di questa spec:** solo il *checker*. L'outreach è un layer separato, sopra, da spec-are dopo.

---

## 1 · Cosa fa (in una riga)

Dato un ente (scuola, poi piccolo comune), determina lo stato di adempimento della **dichiarazione di accessibilità** e ne restituisce un semaforo 🔴/🟡/🟢 con le evidenze. Niente di più ambizioso — vedi §8.

## 2 · Cosa NON fa (paletto anti-suicidio reputazionale)

- **Non è uno scanner WCAG.** Non valuta se il sito è realmente accessibile.
- Non esprime giudizi tecnici sul sito.
- Verifica **solo l'adempimento formale**: la dichiarazione è depositata? è pubblicata nel footer come prescritto? è aggiornata nel ciclo corrente? gli obiettivi (31/3) ci sono?

Questo è voluto: è un check **binario e sempre corretto**, quindi zero rischio di dare risultati sbagliati. L'audit WCAG vero e la remediation dei PDF sono il **pezzo a pagamento** dietro, non questo.

## 3 · La fonte della verità per-scuola (corretto dopo recon)

Il link della dichiarazione è un **UUID casuale** (`https://form.agid.gov.it/view/<uuid>`, es. `03385f60-987f-11f0-a09e-291112af4f6e`). **Non è derivabile dal codice dell'ente** → non si può sondare un URL prevedibile per scuola.

**Verificato (e bocciato) l'open data AgID come scorciatoia.** I dataset su `monitoraggio.accessibilita.agid.gov.it/opendata` sono **solo aggregati per regione/categoria**, NON per ente. File reali ispezionati:
- `dichiarazioni_it.csv` → colonne `anno, des_regione, num_enti_tot, num_enti_con_dich`. Solo conteggi per regione.
- `monitoraggio_it.csv` → colonne `categoria_ipa, regione, num_siti, data_ultimo_monitoraggio`. Solo conteggi per categoria×regione.

Nessun codice IPA, nessun elenco di *quali* enti. → **Non c'è scorciatoia: per sapere se una specifica scuola è in regola bisogna crawlare il suo sito.** Questo è anche un mini-moat: se fosse un CSV bell'e pronto lo userebbe chiunque.

Quindi il checker è **crawl-primario**:

- **Fonte primaria — crawl del footer** (unico modo per il dato per-scuola, ed è anche il check legalmente corretto): la norma impone che il link stia nel **footer**. Per ogni scuola si scarica la home, si cerca un link che matcha `form.agid.gov.it/view/<uuid>`. *Depositata ma non linkata = comunque inadempiente.* Se trovato → si segue il link e si estraggono stato + data.
- **Fonte di contesto — open data AgID** (solo macro, non per-ente): serve a dimensionare il mercato, calcolare il gap regionale, e fare da sanity-check ai risultati del crawl.

**Universo + chiave:** la lista scuole con URL sito arriva da MIUR/IndicePA; la chiave è il **codice IPA / meccanografico**. Matchare per codice, **mai per denominazione** (le diciture variano).

## 3-bis · Dati di mercato (numeri veri, dall'open data AgID 2025)

- **~42% degli enti PA monitorati non ha la dichiarazione.** Su 23.639 enti, 13.734 ne hanno una → ~9.900 scoperti. (Somma nazionale `dichiarazioni_it.csv` 2025.)
- **~8.650 siti scuola/università** nel monitoraggio AgID (somma categoria "Scuole e Università", `monitoraggio_it.csv`, giugno 2025).
- **Campania: 974 siti scuola** monitorati — terzo bacino dopo Lombardia (1.203) e Sicilia (849).

Caveat: il 42% è su *tutti* gli enti (comuni + scuole + altri), perché il file dichiarazioni non è spaccato per categoria. Il dato per-scuola lo produci **tu col crawl** — ed è esattamente il motivo per cui il tool ha valore.

## 4 · Il dato di partenza (universo + contatti)

- **Universo scuole + contatti — CONFERMATO:** dataset MIUR **`SCUANAGRAFESTAT`** ("Informazioni anagrafiche scuole statali"), su dati.istruzione.it, anno 2025/26 (aggiornato 01/09/2025), CSV ~13 MB. URL diretto: `https://dati.istruzione.it/opendata/opendata/catalogo/elements1/leaf/SCUANAGRAFESTAT20252620250901.csv`. Campi rilevanti (da tracciato ufficiale): `CodiceScuola`, `DenominazioneScuola`, `CodiceIstitutoRiferimento`, `IndirizzoScuola`/`CAPScuola`/`DescrizioneComune`/`Provincia`/`Regione`, `DescrizioneTipologiaGradoIstruzioneScuola` (grado), `IndicazioneSedeDirettivo` (SI/NO), **`IndirizzoEmailScuola`**, **`IndirizzoPecScuola`**, **`SitoWebScuola`** ← seed del crawl.
- **Filtra `IndicazioneSedeDirettivo = SI`:** il file ha ~40.000 righe (plessi) ma servono gli **~8.000 istituti principali** — quelli con sito proprio e che depositano la dichiarazione. Triangola con AgID: istituti-sede MIUR ≈ ~8.650 siti scuola monitorati da AgID. Stesso universo.
- La PEC/email è quella **istituzionale** (segreteria), non personale del DS → coerente: scrivi alla segreteria/DSGA.
- **Buco di copertura:** `SCUANAGRAFESTAT` **esclude Trento, Bolzano e Aosta** (sistemi provinciali propri). Trascurabile per Campania/gran parte d'Italia; quelle 3 si gestiscono a parte.
- **Da misurare (non bloccante):** fill-rate reale di `SitoWebScuola` (% righe con URL non vuoto) — download del CSV + conteggio. Dove l'URL manca → stato `indeterminato`, non rosso (§5, no false accuse).

## 5 · Logica del semaforo

Per ogni ente, quattro segnali:

1. **Pubblicata?** link `form.agid.gov.it/view/<uuid>` presente nel footer del sito. **È l'unico segnale per-scuola osservabile** (l'open data non aiuta): se il link c'è, la dichiarazione è sia depositata sia pubblicata; se non c'è è comunque inadempiente — "mai depositata" e "depositata-ma-non-linkata" sono operativamente identici.
2. **Aggiornata?** seguendo il link, data di ultima revisione dentro la finestra corrente. Validità: **24/9 anno N → 23/9 anno N+1** → "aggiornata" se rivista dopo l'ultimo confine 24/9.
3. **Stato di conformità:** conforme / parzialmente conforme / non conforme.
4. **Obiettivi (bonus):** obiettivi di accessibilità presenti (link separato nel footer, scadenza **31/3**).

Classificazione:

| Semaforo | Condizione |
|---|---|
| 🔴 **Rosso** | Nessun link dichiarazione nel footer. Hook più forte. |
| 🟡 **Giallo** | Link presente, ma **scaduto** (non aggiornato nel ciclo) **oppure** stato "non conforme" **oppure** obiettivi mancanti. |
| 🟢 **Verde** | Link presente + aggiornato + stato conforme/parz. conforme + obiettivi presenti. |
| ⚪ **Indeterminato** | Sito assente/irraggiungibile → non si verifica la pubblicazione. **Non** marcare rosso. |

Nota: "parzialmente conforme" è la norma per quasi tutti → resta verde-eleggibile se aggiornato. Solo "non conforme" è un flag.

## 6 · Output (modello dati)

Una riga per ente:

```
codice_ipa, codice_meccanografico, denominazione, regione, grado,
sito_url, pec, email,
footer_link_present (bool), declaration_url, conformity_status, last_review_date, is_current (bool),
objectives_present (bool), objectives_url,
classification (red|yellow|green|unknown),
evidence (lista: url controllati, date trovate, motivo classificazione),
checked_at
```

Due forme di consumo:

- **Batch (CSV/JSON):** tutta la lista → alimenta analisi + cold engine (i rossi sono i lead pre-qualificati).
- **Single-ente (pagina pubblica):** input scuola (cerca per nome/codice) → card semaforo + "ecco cosa manca" + CTA. **È il tool gratis / l'aggancio inbound.**

## 7 · Architettura tecnica

Stack coerente col tuo: **FastAPI + SQLite**, crawler con `httpx` + parser HTML (`selectolax`/BeautifulSoup), scheduler per ri-run periodici, frontend minimale per la pagina di check pubblica.

Componenti:

1. **ingest** — universo scuole (§4): denominazione + codice + URL sito. Job periodico. (L'open data AgID si scarica a parte, solo per le stat aggregate di contesto.)
2. **crawler** — per ogni scuola con sito: fetch home, cerca link `form.agid.gov.it/view/<uuid>` nel footer (dichiarazione + obiettivi). **Educato:** rispetta robots.txt, throttling, UA identificante, cache dei risultati, retry con backoff.
3. **parser** — segue i link trovati, estrae stato + date.
4. **scorer** — applica la logica §5 → classification + evidence.
5. **store + API** — SQLite; endpoint per la pagina single-ente e per l'export batch.

## 8 · Recon ancora da chiudere (prima di buildare)

Verifiche tecniche puntuali, tutte rapide:

- [x] **Schema open data AgID — FATTO:** è **aggregato per regione/categoria**, NON per ente (`dichiarazioni_it.csv` = anno/regione/conteggi; `monitoraggio_it.csv` = categoria/regione/num_siti). Niente scorciatoia → crawl obbligatorio.
- [~] **Universo scuole + sito web — QUASI FATTO:** fonte = MIUR `SCUANAGRAFESTAT` (§4), campi confermati da tracciato (incluso `SitoWebScuola`, email, PEC). Filtrare `IndicazioneSedeDirettivo=SI`. Residuo: misurare il **fill-rate** di `SitoWebScuola` (download CSV + conteggio); esclude TN/BZ/AO.
- [ ] **Parsabilità della pagina dichiarazione:** `form.agid.gov.it/view/<uuid>` — stato e date sono in HTML statico o renderizzati in JS? (Il portale è parso JS-heavy.) Se JS → serve headless render o un endpoint JSON dietro. Determina quanto costa estrarre stato/data.
- [ ] **robots.txt / accesso automatico** dei siti scuola e di AgID per uso automatizzato.

## 9 · Come diventa i tre canali

- **Tool gratis:** la pagina single-ente. "Controlla se la tua scuola è in regola" → semaforo + cosa manca.
- **Inbound:** stessa pagina ottimizzata SEO ("dichiarazione accessibilità scuola [nome]") → chi ha il problema arriva da solo, pre-qualificato.
- **Cold:** run batch → lista rossi → mail personalizzata col risultato specifico + offerta del fix. (Layer separato, da spec-are dopo, con i guardrail legali già discussi.)

---

*Quando il progetto parte, spin-up del set .md solito (CLAUDE.md, DECISIONS.md, FAILURES.md). Per FAILURES.md due nuggets già pronti: (1) "l'URL della dichiarazione è un UUID, non sondabile per codice"; (2) "l'open data AgID è aggregato per regione, NON per ente — non è una scorciatoia al dato per-scuola, il crawl è obbligatorio".*
