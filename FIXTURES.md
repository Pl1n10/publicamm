# FIXTURES.md — `dichiara-check`

Puntatori dati concreti e casi di test reali. **La devbox ha internet: scarica i file tu.**

## Seed — anagrafe scuole statali (MIUR)
- Dataset: `SCUANAGRAFESTAT` ("Informazioni anagrafiche scuole statali"), dati.istruzione.it, licenza IODL 2.0.
- Ultimo CSV (a.s. 2025/26, dati al 01/09/2025, ~13 MB):
  `https://dati.istruzione.it/opendata/opendata/catalogo/elements1/leaf/SCUANAGRAFESTAT20252620250901.csv`
- Pagina catalogo (tracciato record completo + altri formati json/xml/rdf):
  `https://dati.istruzione.it/opendata/opendata/catalogo/elements1/leaf/?datasetId=DS0400SCUANAGRAFESTAT`
- Campi che servono: `CodiceScuola`, `DenominazioneScuola`, `CodiceIstitutoRiferimento`, `IndirizzoScuola`, `DescrizioneComune`, `Provincia`, `Regione`, `DescrizioneTipologiaGradoIstruzioneScuola`, `IndicazioneSedeDirettivo` (filtra `= SI`), `IndirizzoEmailScuola`, `IndirizzoPecScuola`, `SitoWebScuola`.
- Note: **esclude Trento, Bolzano, Aosta** (sistemi provinciali propri). Verifica separatore/encoding e fill-rate di `SitoWebScuola`.

## Target del crawl
- Link da cercare nel footer della home: pattern `https://form.agid.gov.it/view/<uuid>`
- Dichiarazione e obiettivi sono **entrambi** link di questa forma, ma distinti (UUID diversi).

## Casi di test reali

### Positivi (link presente)
```yaml
- nome: I.C. Sinopoli Ferrini
  sito: https://www.icsinopoliferrini.edu.it/
  dichiarazione_2025: https://form.agid.gov.it/view/7079a4c0-9312-11f0-aee1-41300ed387d8
- nome: I.C. Albaro
  sito: https://www.icalbaro.edu.it/
  dichiarazione_2025: https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e
  obiettivi_2025: https://form.agid.gov.it/view/a5168e20-0bcf-11f0-854a-d7c72d6a97fb
```

### Negativi (nessun link → 🔴)
Da pescare al primo crawl: prendi 2-3 istituti il cui footer non contiene alcun link `form.agid.gov.it/view/...` e congelali come fixture negativa.

## Contesto (open data AgID — SOLO statistiche, NON per-ente)
- Pagina: `https://monitoraggio.accessibilita.agid.gov.it/opendata`
- CSV aggregati: `https://monitoraggio.accessibilita.agid.gov.it/data/opendata/dichiarazioni_it.csv` (per regione), `https://monitoraggio.accessibilita.agid.gov.it/data/opendata/monitoraggio_it.csv` (per categoria×regione).
- Numeri utili (2025): ~42% degli enti PA senza dichiarazione (13.734/23.639); ~8.650 siti scuola/università monitorati; Campania 974 siti scuola.
- **Non usare questi file per il dato per-scuola** — vedi `FAILURES.md` F-002.
