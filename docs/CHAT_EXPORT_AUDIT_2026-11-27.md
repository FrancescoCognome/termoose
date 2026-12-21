# Audit dell'esportazione delle chat di progetto — 27 novembre 2026

## Identità e integrità della fonte

| Campo | Valore |
|---|---|
| Archivio | `chat-export-openai-project-Termoose-1795774666407.zip` |
| SHA-256 | `f90aa3d9ea749e7a97b39749e89b085013dcd9a9a035e7e327250a22ec8a4d20` |
| Dimensione | 4.064.327 byte |
| Data export | 27-11-2026 11:17:46 +01:00 |
| Conversazioni dichiarate dall'export | 59 |
| Conversazioni esportate | 58 |
| Conversazioni fallite | 1 |
| Elementi ZIP | 59: 58 file Markdown e `export-failures.md` (solo nell'archivio ZIP originale; non presente nel repository) |
| Intervallo dei timestamp interni | 20-11-2026 11:40:59 → 27-11-2026 10:00:43 +01:00 |

**Copertura dell'archivio e copertura effettiva vanno distinte:** lo ZIP originale contiene 58 conversazioni e registra `TermSearch (7)`, ID `6b072373-3168-83ed-97e4-97cdac92d7c7`, come `Failed to fetch`. Il 27 novembre l'utente ha fornito separatamente il testo integrale di quella conversazione (timestamp interno 25-11-2026 19:05:40 +01:00). La copertura delle fonti testuali disponibili è quindi **59/59**, pur restando l'archivio ZIP originale 58/59. Il testo recuperato è sintetizzato in `TERMSEARCH_QWEN_REASONING_2026-11-25.md`; non è stato aggiunto retroattivamente allo ZIP né ne modifica l'hash.

L'archivio integrale resta fuori dal repository per dimensione e privacy. Il suo hash identifica la copia analizzata. Le chat precedenti DeepSeek/Claude e la documentazione Termux del 22 novembre restano fonti separate già registrate.

## Inventario per filone

| Filone | File esportati | Periodo dei timestamp interni | Copertura e destinazione canonica |
|---|---:|---|---|
| Rizzo-PII | 29 | 22–25 novembre | Implementazione detector/validator/phone detector, servizio, adapter, test e tentativo d'integrazione. Vedi `PII_PIPELINE_AUDIT_2026-11-27.md`. |
| TermSearch | 17 | 20–26 novembre | Decisioni hybrid/Balanced, Quick/Balanced/Deep, modelli, schema JSON, audit checkout e proposta d1 shadow. Vedi `WEB_SEARCH.md` e `SOURCE_INVENTORY.md`. |
| Repository Termoose | 4 | 26–27 novembre | Nome Termoose, GitHub privato, monorepo modulare, repository come fonte del codice proprietario, progetti upstream separati e futura migrazione a Gitea su Disroot. Vedi `REPOSITORY_STRUCTURE.md`, `DECISIONS.md` e roadmap. |
| Memoria progetto | 1 | 22 novembre | Fondazioni, preferenze operative e aggiornamento della documentazione; le memorie sono sintesi, non prove runtime. |
| RAG | 1 | 26 novembre | Architettura local-first con SQLite e backend MongoDB Atlas opzionale. Vedi `RAG_ARCHITECTURE_DECISION_2026-11-26.md`. |
| Reranker GGUF | 1 | 26 novembre | Qwen3-Reranker-0.6B come primo candidato; mxbai 1.5B e Qwen 4B come alternative da benchmarkare. |
| Likes Hugging Face | 1 | 26 novembre | Classificazione dei modelli installati, pianificati, da valutare e di riferimento; non è un inventario live. |
| LanguageTool | 1 | 20 novembre | Dipendenza candidata e piano di valutazione; nessuna installazione o integrazione runtime. PR #12 è stata unita in main; l'installazione e l'integrazione runtime restano fuori ambito. |
| Porte locali | 1 | 26 novembre | Richiesta e pubblicazione di `PORTS.md`; la nuova evidenza PII aggiunge l'assegnazione storica 8098. |
| Liara Toolkit | 1 | 26 novembre | Dipendenza di riferimento e design del runtime compatibile; nessuna copia del toolkit o test Termux. |
| Goose Markdown renderer | 1 | 25 novembre | Scelta utente di renderer Markdown nativo in tempo reale con estetica ibrida; non implementato. |

## Risultati sostanziali emersi dalla riconciliazione

### Rizzo-PII

Le chat aggiungono evidenza successiva alle catture parziali del 23 novembre:
- servizio Python standalone autenticato, endpoint locale storico `127.0.0.1:8098`;
- test riportati: 14/14 per il servizio e 6/6 per l'adapter;
- test end-to-end con dati sintetici: prepare/pseudonimizzazione, risposta simulata, restore esatto e token monouso superati; stato finale riportato `model_loaded: true` e `pending_requests: 0`;
- pacchetto d'integrazione preparato e testato su copie/mock (11/11 nella versione finale; una successiva review dichiara 8 verifiche), ma **l'installazione non è stata completata**;
- l'export documenta che lo ZIP non era disponibile nella sessione in cui l'utente ha chiesto istruzioni d'installazione. Non risulta una patch applicata al router né un gate PII pre-egress attivo.

La prova storica del servizio standalone non va confusa con integrazione del router, protezione di tutti i provider o stato attuale del processo.

### TermSearch

L'architettura hybrid/Balanced, i ruoli AILO/Obsessive/Qwen e il contratto JSON sono già descritti in `WEB_SEARCH.md`. La conversazione TermSearch (14) documenta un audit del codice e una proposta di integrazione shadow di d1 (TS-D01); l'ultimo messaggio chiede autorizzazione e nell'export non compare una risposta affermativa. **La patch shadow non è autorizzata né dimostrata implementata.** Le modifiche locali al checkout restano da preservare e riconciliare separatamente.

### TermSearch (7) — conversazione recuperata separatamente

La conversazione documenta la diagnosi del thinking di Qwen3.5-0.8B su llama.cpp b12212. Senza reasoning budget controllato, una richiesta con `max_tokens=3072` ha prodotto 11.378 caratteri di reasoning, zero content e `finish_reason=length`. Con `--reasoning-budget 512`, il test streaming ha prodotto 2.315 caratteri di reasoning, 208 di risposta finale e `finish_reason=stop`. L'utente ha approvato 1536 come budget standard (contesto 8192, max output almeno 3072), ma il successivo riavvio è fallito perché la porta 8093 era ancora occupata; la chat termina prima di identificare il processo rimasto. Quindi 512 è testato, 1536 è approvato ma non dimostrato attivo da questa fonte. Dettagli: `TERMSEARCH_QWEN_REASONING_2026-11-25.md`.

### RAG e retrieval

La proposta è local-first: Embedding Gemma 2 in locale; SQLite per metadati e persistenza; FTS5 per ricerca testuale; sqlite-vec come candidato da verificare; MongoDB Atlas opzionale per Vector Search, Atlas Search e fusione RRF. Nessun sistema RAG è dichiarato operativo.

### Modelli

Il catalogo dei Likes è una fonte di candidati e riferimenti, non una prova di installazione. L'export distingue esplicitamente AILO Events da AILO Search e Qwen3.5-0.8B da Qwen3-Reranker-0.6B. La scelta del reranker resta da validare con benchmark italiano; non sono documentati installazione o benchmark locale.

### Goose e LanguageTool

Il renderer Markdown nativo è una direzione approvata dall'utente, ma richiede audit dei sorgenti Goose 1.6.0 e toolchain Rust. LanguageTool resta una dipendenza candidata, con valutazione e piano documentati nella PR #12; non è installato.

## Matrice di copertura

| Area | Stato dopo questo export |
|---|---|
| Cronologia e decisioni principali | Copertura testuale 59/59 (58 nello ZIP + TermSearch (7) fornita separatamente) |
| Rizzo-PII standalone | Test storici documentati; codice sorgente da migrare/revisionare e installazione non conclusa |
| Rizzo-PII → router/cloud | Non integrato; fail-closed e copertura di tutte le route non verificati |
| TermSearch | Documentazione ampia; contenuti di tutte le 17 chat esportate più TermSearch (7) fornita separatamente; checkout locale dirty da preservare; d1 shadow non autorizzato |
| RAG | Proposta architetturale, non implementazione |
| Modelli/Reranker | Catalogo e shortlist; nessuna nuova installazione dimostrata |
| LanguageTool | Documentazione consolidata e PR #12 unita; nessun runtime |
| Liara | Design e piano di test già registrati; Fase 0 del contratto modello ancora bloccante |
| Goose Markdown renderer | Design approvato, non implementato |
| Runtime Termux | Nessuna verifica live prodotta da questo export |

## Regole di interpretazione

1. Un output terminale in una chat prova soltanto quel test, in quella data e configurazione.
2. Una patch ZIP preparata o testata su copie non equivale a installazione.
3. Una proposta dell'assistente non diventa decisione senza accettazione dell'utente.
4. Un servizio testato in passato non è prova che sia ancora in esecuzione.
5. Le conversazioni integrali non vengono copiate nel repository; si conservano hash, provenienza, decisioni, risultati e gap.
6. La copertura testuale delle conversazioni OpenAI è ora 59/59 (58 nello ZIP più TermSearch (7) fornita separatamente). La convergenza documentale della knowledge base è **completa per il corpus di fonti disponibile e revisionato**. Il codice PII da revisionare, i gap runtime e gli altri checkout/integrazioni da verificare sono attività tecniche separate.
