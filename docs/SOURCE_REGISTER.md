# Registro delle fonti e provenienza

## Fonti primarie

1. **Kai + Goose - Parte 1.md** — conversazione storica iniziata il 22 ottobre 2026; contiene evoluzione iniziale, Termux/llama.cpp, modelli e prove iniziali. Molte informazioni sono superate da Parte 2 e memoria più recente.
2. **Kai + Goose - Parte 2.md** — conversazione Claude iniziata il 16 novembre 2026; fase Goose/router, delega a MiniCPM, prove agentiche e aggiornamenti fino al 22 novembre.
3. **Memoria Claude.txt** — riepilogo aggiornato in più date, ultima data visibile 22 novembre 2026; schede su preferenze operative, modelli, agenda/Mindwtr e Goose/router. Sintesi, non sostituto di log o file runtime.
4. **Decisioni conversazionali di progetto** — Prompt Manager con budget adattivo, Language Manager, Index-Translate, LLM Council e Conversation Manager.
5. **Documentazione baseline** — archivio `Kai_Termux_Documentazione_2026-11-22.zip`, consolidato al 22 novembre 2026.

6. **Conversazioni TermSearch del 20 e 25 novembre 2026** — decisioni su aggregatore hybrid, priorità Balanced, Quick/Balanced/Deep, modelli, escalation d1 e schema JSON 1.0. I prompt integrali e il codice multi-modello risultano in parte proposte, non implementazioni verificate.
7. **Repository esterno [DioNanos/termsearch](https://github.com/DioNanos/termsearch)** — codice Node.js/Express ispezionato alla release 0.3.16, commit remoto main 21d9758e253f1ff9d7c5943e1935b453e5e61cf3. L'ispezione remota non certifica il working tree locale ~/termsearch né eventuali modifiche non pushate.
8. **Cattura router read-only 26-11-2026 19:24** — `termoose-router-audit-20261126-192451.tar.gz`; confronto del sorgente live con la ricostruzione congelata, configurazione Goose legacy e adattatore PII. Nessun test runtime o modifica al dispositivo.
9. **Cattura launcher/config read-only 26-11-2026 22:07** — `termoose-launchers-audit-20261126-220758.tar.gz`; launcher modelli, router, `agenda.py`, `agenda.json` e configurazione Goose attiva. Hash SHA-256 `aefd9957f76171b8620cdeb5e346bd0f6a2c49f830387a2042cdaeacc45f97b9`. Nessun processo avviato o fermato.
10. **TermSearch — conversazione di progetto del 20–25 novembre 2026** — scelte hybrid/Balanced, Qwen3.5-0.8B, ruoli dei modelli, schema JSON e escalation Quick/Balanced/Deep; stato ricostruito in `WEB_SEARCH.md` e `MODELS.md`.
11. **Audit cronologico chat — 27 novembre 2026** — `CHAT_CHRONOLOGY_AUDIT_2026-11-27.md`; ricostruzione delle tappe e delle decisioni principali dalle due esportazioni Kai+Goose, con riferimenti a righe, classificazione delle prove e mappa verso i documenti canonici.
12. **Audit pipeline Rizzo-PII — 27 novembre 2026** — `PII_PIPELINE_AUDIT_2026-11-27.md`; decisione utente per opzione A (microservizio Python), stato di non-integrazione al 26-11, limiti delle prove e gate proposti per l'egress remoto.
13. **Audit inventario modelli — 27 novembre 2026** — `MODEL_INVENTORY_AUDIT_2026-11-27.md`; confronto di ruoli, prove e configurazioni tra chat, memoria, catalogo e launcher catturati.
14. **Cattura PII detector — Library, 23 novembre 2026** — `Testo incollato.txt` (15.497 byte, 535 righe); include benchmark contestuale sintetico, sorgente phone_detector.py e un estratto parziale di pii_detector.py. Non contiene output del benchmark né pseudonimizzatore completo.
15. **Cattura router storico — Library, 23 novembre 2026** — `Testo incollato(1).txt` (13.309 byte, 238 righe); estratto del router con cloud_request, shadow, relay e chiamata diretta al provider; utile per verificare assenza di gate PII e presenza di log con testo utente.
16. **Export Termux lean v3 — 27 novembre 2026** — `termoose-lean-export-v3-20261127-105451.tar.gz`, SHA-256 `852721c9dd21064f0969c806eb449fe89ff46aeebe7031aabeee6dfc2ddf5c61`; acquisizione read-only dei workspace `kai-ecosystem` e `termsearch`, con manifest verificato. L'audit è in `TERMUX_EXPORT_V3_AUDIT_2026-11-27.md`. L'archivio grezzo non è committato; modelli, directory runtime, segreti, database, log, backup e dipendenze sono esclusi.

## Provenienza e conflitti

Gli hash delle due esportazioni chat e della memoria Claude, insieme all'hash del bundle documentale 22-11 e alla matrice di copertura, sono registrati in `KNOWLEDGE_BASE_AUDIT_2026-11-26.md`.

- Dati storici accompagnati da una data.
- La memoria può comprimere o semplificare prove diverse.
- In caso di conflitto, conservare la differenza e indicare quale decisione più recente prevale.
- Nessuna fonte documentale prova lo stato runtime attuale del telefono.
- Prima di una modifica operativa, interrogare Termux e leggere i file effettivi.

## Limiti

La baseline documentale non è un audit live di Termux. Non certifica file runtime, router, provider, API, processi o porte attivi.