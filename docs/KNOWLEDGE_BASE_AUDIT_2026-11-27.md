# Audit di convergenza della knowledge base — 27 novembre 2026

## Esito sintetico

**La knowledge base è confluita nel repository in misura ampia ma non completa.** L'export ZIP contiene 58 conversazioni su 59; il testo della 59ª (TermSearch (7)) è stato poi fornito separatamente, portando la copertura testuale a 59/59. La riconciliazione aggiorna la storia di Rizzo-PII e documenta RAG, reranking, catalogo dei Likes, LanguageTool, Liara, porte, renderer Markdown Goose e diagnosi Qwen.

Non considero la migrazione conclusa in senso assoluto:
- lo ZIP ha omesso `TermSearch (7)` (`Failed to fetch`), ma il testo integrale è stato fornito separatamente il 27 novembre: copertura testuale effettiva 59/59;
- il checkout locale TermSearch resta separato e con modifiche non committate da preservare;
- il codice PII disponibile nel workspace Termux non è ancora stato revisionato e migrato in `apps/privacy/`;
- Rizzo-PII è stato testato come servizio standalone, ma non è integrato nel router e non protegge l'egress;
- RAG, LanguageTool e renderer Goose sono progetti documentati, non runtime implementati;
- nessuna verifica live del telefono è stata eseguita durante questa riconciliazione.

Le conversazioni integrali e gli archivi grezzi restano fuori da Git. Il repository conserva sintesi curate, decisioni, prove, hash e provenienza.

## Fonti confrontate

| Fonte | Copertura | Ruolo |
|---|---|---|
| `Kai + Goose - Parte 1.md` e `Parte 2.md` | 22 ottobre–22 novembre | Cronologia storica e prove iniziali |
| `Memoria Claude.txt` | fino al 22 novembre | Sintesi dello stato e preferenze, non prova primaria |
| `Kai_Termux_Documentazione_2026-11-22.zip` | 17 documenti | Baseline curata |
| Catture router/launcher del 26 novembre | sorgenti e configurazioni read-only | Provenienza, non runtime live |
| Export Termux lean v3 | 27 novembre | Hash sorgenti, Agenda, PII e inventario checkout |
| Export chat OpenAI Termoose + recupero separato | 58/59 nello ZIP + testo separato della 59ª conversazione, 20–27 novembre | Decisioni e test delle sessioni recenti; copertura testuale complessiva 59/59 |
| Catture Library del 23 novembre | estratti PII e router | Evidenza parziale precedente alle catture successive |

### Integrità export chat OpenAI

- Archivio: `chat-export-openai-project-Termoose-1795774666407.zip`
- SHA-256: `f90aa3d9ea749e7a97b39749e89b085013dcd9a9a035e7e327250a22ec8a4d20`
- Dimensione: 4.064.327 byte.
- 59 conversazioni dichiarate, 58 esportate, una fallita.
- Conversazione non presente nello ZIP: `TermSearch (7)`, ID `6b072373-3168-83ed-97e4-97cdac92d7c7`; testo integrale fornito separatamente il 27-11-2026. L'archivio resta 58/59, la copertura testuale effettiva è 59/59.
- Inventario e risultati: [CHAT_EXPORT_AUDIT_2026-11-27.md](CHAT_EXPORT_AUDIT_2026-11-27.md).

## Matrice di copertura aggiornata

| Area | Stato nel repository | Lacune residue |
|---|---|---|
| Visione, architettura e decisioni | Buono; fonti e decisioni curate | Continuare a separare decisioni utente, proposte e stato implementato |
| Router Goose mantenuto | Codice e test offline presenti; PR #38 riconcilia guardia SSE | Autenticazione locale, semaphore cloud, integrazione PII, verifica Goose/Termux |
| Agenda/Mindwtr | Provenienza di `agenda.py` v2 chiusa; ProcessSpecs Agenda/Coding | Diff semantico `agenda.json`, integrità concorrenza snapshot, timezone/all-day e test runtime |
| TermSearch | Architettura, contratto e conversazioni 59/59 documentati; checkout auditato separatamente | Preservare working tree dirty; verificare configurazione Qwen 1536 e testare contratto/multi-modello; d1 shadow non autorizzato |
| Rizzo-PII | Architettura, sorgenti e test storici standalone documentati | Migrare/revisionare sorgenti, installazione non completata, nessun gate egress nel router, test fail-closed end-to-end con provider reale non eseguito |
| Modelli | Catalogo installati/testati e audit sorgenti; Likes classificati | Inventario live, hash GGUF, benchmark comparativi e decisione reranker |
| RAG/Knowledge | Visione e architettura candidata documentate | Nessun ingest/retrieval operativo; corpus, chunking, embedding e backend da benchmarkare |
| Liara | Dipendenza e design/test plan documentati | Fase 0 del contratto training ancora bloccante; nessun nuovo test Termux |
| LanguageTool | Dipendenza registrata; PR #12 con piano documentale ancora aperta | Java/runtime, RAM, qualità italiana, porta e primo consumer da verificare |
| Goose Markdown renderer | Design approvato documentato | Recuperare sorgenti Goose 1.6.0, toolchain Rust, prototipo, test streaming e rollback |
| Porte locali | Registro centrale aggiornato; 8098 aggiunta come test storico PII | Nessun inventario socket live |
| Governance repository | Monorepo modulare, manifest, CI e roadmap | Issue #10, pin dipendenze/Actions, protezione branch e qualità metadata ancora da completare |

## Riconciliazioni che modificano gli audit precedenti

### Rizzo-PII: servizio standalone testato, router ancora non protetto

L'audit del 26 novembre era corretto rispetto alla cattura disponibile in quel momento: il router non importava l'adapter e il bundle non conteneva una dipendenza richiesta. L'export chat aggiunge prove successive:
- servizio Python standalone autenticato, endpoint locale storico `127.0.0.1:8098`;
- 14/14 test del servizio e 6/6 test dell'adapter riportati superati;
- test end-to-end sintetico con prepare/pseudonimizzazione, risposta simulata, restore esatto e token monouso superato; stato finale riportato `model_loaded: true` e `pending_requests: 0`;
- pacchetto d'integrazione testato su copie/mock (11/11 nella versione finale; una successiva review dichiara 8 verifiche), ma **l'installazione non è stata completata**;
- l'export documenta che lo ZIP non era disponibile nella sessione in cui l'utente ha chiesto istruzioni d'installazione. Non risulta una patch applicata al router né un gate PII pre-egress attivo.

La prova storica del servizio standalone non va confusa con integrazione del router, protezione di tutti i provider o stato attuale del processo.

### TermSearch (7) recuperata separatamente

La conversazione del 25-11 aggiunge una prova importante sul thinking di Qwen3.5: senza budget controllato la generazione ha esaurito `max_tokens` nel reasoning; con budget 512 ha prodotto reasoning e risposta finale (`finish_reason=stop`). L'utente ha approvato 1536, ma il riavvio è fallito per porta 8093 occupata e la chat non contiene il controllo PID successivo. Non si può quindi attribuire a questa fonte la conferma runtime di 1536. La sintesi probatoria è in `TERMSEARCH_QWEN_REASONING_2026-11-25.md`.

### RAG e reranker

La proposta local-first SQLite + Embedding Gemma 2 + Atlas opzionale è ora formalizzata. La scelta non è stata approvata come implementazione e non esiste un RAG operativo. Qwen3-Reranker-0.6B è un candidato iniziale approvato per valutazione, non un modello installato o una scelta finale di produzione.

### Goose renderer

La direzione del renderer Markdown in tempo reale con estetica ibrida è stata accettata dall'utente. Il sorgente Goose 1.6.0 e la toolchain non sono stati ancora recuperati/verificati; non è stata modificata l'installazione.

### TermSearch

La proposta d'integrazione shadow d1 TS-D01 termina con una richiesta di autorizzazione. L'export non contiene l'approvazione dell'utente né una patch successiva: non va registrata come implementata o autorizzata.

## Stato PR e repository al momento dell'audit

- PR #37: roadmap e riconciliazione export Termux v3, CI risultata verde nella verifica precedente.
- PR #38: riconciliazione stato sicurezza router/SSE, CI risultata verde nella verifica precedente.
- PR #12: documentazione LanguageTool, ancora aperta.
- PR #39: presente riconciliazione dell'export chat, aperta e basata sul branch della PR #37; la CI non risultava ancora associata al momento di questo audit.
- Nessuna PR viene considerata integrata in `main` finché GitHub non riporta il merge.
- Nessun file, processo, servizio o configurazione Termux è stato modificato.

## Criteri per dichiarare convergenza

1. Copertura delle conversazioni: completata a livello di contenuto (58 chat nello ZIP + TermSearch (7) fornita separatamente); conservare separata la provenienza e l'hash dell'archivio originale.
2. Revisionare i sorgenti PII completi, test e dipendenze; migrare solo una copia verificata in `apps/privacy/`.
3. Integrare PII nel percorso outbound con fail-closed per ogni provider, log minimizzati e test sintetici end-to-end.
4. Chiudere i gap Agenda e TermSearch senza sovrascrivere dati o working tree locali.
5. Verificare che ogni decisione importante sia collegata a fonte, data, stato e documento canonico.
6. Mantenere separati test storici, test CI, audit sorgente e verifiche runtime live.

**Conclusione:** la copertura documentale è migliorata e la maggior parte della conoscenza utile delle 58 chat è stata ricondotta a documenti canonici. La knowledge base rimane **parzialmente convergente**, non completa e non equivalente a una distribuzione runtime riproducibile.
