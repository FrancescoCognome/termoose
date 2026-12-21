# Registro delle fonti e provenienza

## Fonti primarie

1. **Kai + Goose - Parte 1.md** — conversazione storica iniziata il 22 ottobre 2026; contiene evoluzione iniziale, Termux/llama.cpp, modelli e prove iniziali. Molte informazioni sono superate da Parte 2 e memoria più recente.
2. **Kai + Goose - Parte 2.md** — conversazione Claude iniziata il 16 novembre 2026; fase Goose/router, delega a MiniCPM, prove agentiche e aggiornamenti fino al 22 novembre.
3. **Memoria Claude.txt** — riepilogo aggiornato in più date, ultima data visibile 22 novembre 2026; schede su preferenze operative, modelli, agenda/Mindwtr e Goose/router. Sintesi, non sostituto di log o file runtime.
4. **Decisioni conversazionali di progetto** — Prompt Manager con budget adattivo, Language Manager, Index-Translate, LLM Council e Conversation Manager.
5. **Documentazione baseline** — archivio `Kai_Termux_Documentazione_2026-11-22.zip`, consolidato al 22 novembre 2026 (SHA-256 `c97645e9b41711b863d6a43147d84d15c670f780bf318baf10a54c47f86fb84a`). Il README caricato separatamente è byte-identico al membro `README.md` dell'archivio (SHA-256 `7c64c99db945232b9e9fea1a12af6b4e39f4239875104be21e0c628c5b6e26bd`).

6. **Conversazioni TermSearch del 20–26 novembre 2026** — serie di conversazioni su aggregatore hybrid, priorità Balanced, Quick/Balanced/Deep, modelli, escalation d1 e schema JSON 1.0. La voce 10 è un rinvio descrittivo allo stesso filone, non una seconda fonte indipendente. I prompt integrali e il codice multi-modello risultano in parte proposte, non implementazioni verificate.
7. **Repository esterno [DioNanos/termsearch](https://github.com/DioNanos/termsearch)** — codice Node.js/Express ispezionato alla release 0.3.16, commit remoto main 21d9758e253f1ff9d7c5943e1935b453e5e61cf3. L'ispezione remota non certifica il working tree locale ~/termsearch né eventuali modifiche non pushate.
8. **Cattura router read-only 26-11-2026 19:24** — `termoose-router-audit-20261126-192451.tar.gz`; confronto del sorgente live con la ricostruzione congelata, configurazione Goose legacy e adattatore PII. Nessun test runtime o modifica al dispositivo.
9. **Cattura launcher/config read-only 26-11-2026 22:07** — `termoose-launchers-audit-20261126-220758.tar.gz`; launcher modelli, router, `agenda.py`, `agenda.json` e configurazione Goose attiva. Hash SHA-256 `aefd9957f76171b8620cdeb5e346bd0f6a2c49f830387a2042cdaeacc45f97b9`. Nessun processo avviato o fermato.
10. **Rinvio al filone TermSearch (voce 6, non fonte distinta)** — la voce è mantenuta per continuità del registro; non va conteggiata come ulteriore conversazione o archivio. La sintesi canonica è in `WEB_SEARCH.md` e `MODELS.md`.
11. **Audit cronologico chat — 27 novembre 2026** — `CHAT_CHRONOLOGY_AUDIT_2026-11-27.md`; ricostruzione delle tappe e delle decisioni principali dalle due esportazioni Kai+Goose, con riferimenti a righe, classificazione delle prove e mappa verso i documenti canonici.
12. **Audit pipeline Rizzo-PII — 27 novembre 2026** — `PII_PIPELINE_AUDIT_2026-11-27.md`; decisione utente per opzione A (microservizio Python), stato di non-integrazione al 26-11, limiti delle prove e gate proposti per l'egress remoto.
13. **Audit inventario modelli — 27 novembre 2026** — `MODEL_INVENTORY_AUDIT_2026-11-27.md`; confronto di ruoli, prove e configurazioni tra chat, memoria, catalogo e launcher catturati.
14. **Cattura PII detector — Library, 23 novembre 2026** — `Testo incollato.txt` (15.497 byte, 535 righe); include benchmark contestuale sintetico, sorgente phone_detector.py e un estratto parziale di pii_detector.py. Non contiene output del benchmark né pseudonimizzatore completo.
15. **Cattura router storico — Library, 23 novembre 2026** — `Testo incollato(1).txt` (13.309 byte, 238 righe); estratto del router con cloud_request, shadow, relay e chiamata diretta al provider; utile per verificare assenza di gate PII e presenza di log con testo utente.
16. **Export Termux lean v3 — 27 novembre 2026** — `termoose-lean-export-v3-20261127-105451.tar.gz`, SHA-256 `852721c9dd21064f0969c806eb449fe89ff46aeebe7031aabeee6dfc2ddf5c61`; acquisizione read-only dei workspace `kai-ecosystem` e `termsearch`, con manifest verificato. L'audit è in `TERMUX_EXPORT_V3_AUDIT_2026-11-27.md`. L'archivio grezzo non è committato; modelli, directory runtime, segreti, database, log, backup e dipendenze sono esclusi.

17. **Export chat OpenAI del progetto Termoose — 27 novembre 2026** — archivio `chat-export-openai-project-Termoose-1795774666407.zip`, SHA-256 `f90aa3d9ea749e7a97b39749e89b085013dcd9a9a035e7e327250a22ec8a4d20`, 4.064.327 byte. Export dichiara 59 conversazioni, 58 riuscite e una fallita (`TermSearch (7)`, ID `6b072373-3168-83ed-97e4-97cdac92d7c7`). Inventario, risultati e gap: `CHAT_EXPORT_AUDIT_2026-11-27.md`. Archivio integrale non committato per privacy/dimensione.
18. **Design RAG e catalogo modelli Likes — 26 novembre 2026** — conversazioni `Creare un sistema RAG`, `Confronta modelli reranker GGUF` e `Accesso modelli preferiti`; sintesi curate in `RAG_ARCHITECTURE_DECISION_2026-11-26.md` e `MODEL_CANDIDATES_AND_LIKES_2026-11-26.md`. Proposte e candidati non equivalgono a installazioni.
19. **Design renderer Markdown Goose — 25 novembre 2026** — conversazione `Script stile Markdown`; scelta utente di rendering nativo in tempo reale, estetica ibrida. Sintesi in `GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md`; non implementato.
20. **TermSearch (7), testo integrale fornito separatamente il 27 novembre 2026** — conversazione ID `6b072373-3168-83ed-97e4-97cdac92d7c7`, timestamp interno 25-11-2026 19:05:40 +01:00. Non presente nello ZIP originale (che riporta `Failed to fetch`); recuperata tramite testo incollato dall'utente. Documenta il test thinking di Qwen3.5-0.8B: budget 512 riuscito, 1536 approvato ma riavvio non riuscito per porta occupata. Sintesi canonica: `TERMSEARCH_QWEN_REASONING_2026-11-25.md`.

21. **Conversazione «Come funziona SayWhen» — 19 novembre 2026** — esplorazione del repository `dmi3dmi3/saywhen` e del flusso frase naturale → evento Android. La risposta, basata sul README upstream, descrive un parser Kotlin locale/offline che estrae data, ora, ricorrenza, durata e promemoria e crea eventi tramite Android CalendarContract. La conversazione non documenta integrazione diretta con Tasks.org (SayWhen crea eventi calendario, non task indipendenti) e non contiene una decisione dell'utente di adottare SayWhen come dipendenza Termoose. Riferimento esplorativo, non decisione di progetto. La conversazione è esterna all'export OpenAI Termoose e non è stata fornita come file autonomo; non è disponibile un hash del transcript.

## Provenienza e conflitti

Gli hash delle due esportazioni Kai+Goose, della memoria Claude e del bundle documentale 22-11 sono registrati in `KNOWLEDGE_BASE_AUDIT_2026-11-26.md`. L'hash dell'export OpenAI Termoose è in `CHAT_EXPORT_AUDIT_2026-11-27.md` e `KNOWLEDGE_BASE_AUDIT_2026-11-27.md`; la mappa completa fonte → documento canonico è in `REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27.md`.

- Dati storici accompagnati da una data.
- La memoria può comprimere o semplificare prove diverse.
- In caso di conflitto, conservare la differenza e indicare quale decisione più recente prevale.
- Nessuna fonte documentale prova lo stato runtime attuale del telefono.
- Prima di una modifica operativa, interrogare Termux e leggere i file effettivi.

## Limiti

La baseline documentale non è un audit live di Termux. Non certifica file runtime, router, provider, API, processi o porte attivi.

## Ispezione repository TermSearch — 17 dicembre 2026

Il repository pubblico [DioNanos/termsearch](https://github.com/DioNanos/termsearch) è stato verificato in sola lettura tramite GitHub API. `main` punta a `21d9758e253f1ff9d7c5943e1935b453e5e61cf3` (commit 11 giugno 2026), `package.json` dichiara 0.3.16, Apache-2.0, Node.js >=18 ed Express come unica dipendenza diretta. Sono stati letti `src/search/engine.js`, `src/fetch/document.js`, `src/fetch/ssrf-guard.js`, `src/api/routes.js`, `src/config/defaults.js` e `src/ai/orchestrator.js`. Il tree contiene solo i test `host-guard` e `ssrf-guard`; non è presente una suite specifica per crawling, extraction o AI orchestration. La scheda canonica è in `TERMSEARCH/`; nessun file upstream o checkout locale è stato modificato.


## Validazione del catalogo documentale — 17 dicembre 2026

La prima validazione automatica del catalogo è stata aggiunta a `scripts/validate_repo.py`. Il controllo confronta esattamente i percorsi Markdown del manifest con quelli del catalogo, verifica unicità, target esistenti, vocabolario degli stati, fonti canoniche, destinazioni di distillazione e conteggi dichiarati. I test sintetici sono in `tests/docs/test_documentation_catalog.py`; la CI esegue la suite dedicata. Il controllo non certifica la correttezza semantica della classificazione, che resta soggetta a review umana.
