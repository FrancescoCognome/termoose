# Audit di convergenza della knowledge base — 27 novembre 2026

## Esito sintetico

**La convergenza documentale della knowledge base è completa per il corpus di fonti disponibile e revisionato.** L'export ZIP contiene 58 conversazioni su 59; il testo integrale della 59ª (TermSearch (7)) è stato fornito separatamente, portando la copertura testuale effettiva a 59/59. Le informazioni pertinenti — decisioni, alternative, autorizzazioni, test, risultati negativi, vincoli e stato — sono state ricondotte ai documenti canonici, alla cronologia e ai registri di provenienza.

Questa dichiarazione riguarda esclusivamente la **documentazione e la conoscenza di progetto**, non la migrazione del codice né l'implementazione:
- il checkout locale TermSearch resta un progetto separato e con modifiche non committate da preservare;
- i sorgenti Rizzo-PII sono disponibili nella fonte acquisita, ma revisione, migrazione e integrazione nel router restano attività tecniche;
- Rizzo-PII è stato testato storicamente come servizio standalone, ma non è integrato nel router e non protegge l'egress;
- RAG, LanguageTool e renderer Goose sono documentati, non runtime implementati;
- le verifiche live del telefono appartengono ai rispettivi workstream runtime e non sono un criterio per dichiarare conclusa la migrazione documentale.

Le trascrizioni integrali, gli archivi grezzi e gli allegati privati restano fuori da Git per scelta. Il repository conserva sintesi curate, decisioni, prove, hash e provenienza. La completezza documentale non certifica che ogni dettaglio di ogni sorgente sia stato trascritto parola per parola, né che il codice sia stato migrato.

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

## Stato PR e repository — aggiornamento 27 novembre 2026

Lo snapshot storico sottostante è stato superato dalla successiva riconciliazione GitHub. Le PR documentali pertinenti #12, #37, #38 e #39 sono state tutte unite in `main`, ciascuna dopo CI verde. La PR #39 è stata ricostruita sul tree aggiornato di `main` dopo il conflitto di retargeting.

| PR | Contenuto | Merge commit |
|---|---|---|
| #12 | Documentazione LanguageTool | `28ea63ae7ed988f185574a9442ed99be74e33f4d` |
| #37 | Export Termux v3, roadmap e riconciliazioni | `bbc3e3b5c44ebcb4c58c879aaf5d80605e3a52e7` |
| #38 | Router/SSE e stato sicurezza | `dd853b14e2a6ce239cc838670d0a77161f6bc3a0` |
| #39 | Export chat e riconciliazione documentale | `fcc6129b410a9a4d9dfc7af79359183852c769db` |

La baseline risultante è stata poi aggiornata con il commit `64157aecbf16df4175eea53c1160fd9409f976ee` (27-11-2026). La CI sul commit finale allora verificato è la run [46037523271](https://github.com/FrancescoCognome/termoose/actions/runs/46037523271), conclusa con successo. Il backlog tecnico e l'issue #13 restano distinti dalla convergenza documentale.

## Criteri per dichiarare convergenza

1. Copertura delle conversazioni: completata a livello di contenuto (58 chat nello ZIP + TermSearch (7) fornita separatamente); conservare separata la provenienza e l'hash dell'archivio originale.
2. Revisionare i sorgenti PII completi, test e dipendenze; migrare solo una copia verificata in `apps/privacy/`.
3. Integrare PII nel percorso outbound con fail-closed per ogni provider, log minimizzati e test sintetici end-to-end.
4. Chiudere i gap Agenda e TermSearch senza sovrascrivere dati o working tree locali.
5. Verificare che ogni decisione importante sia collegata a fonte, data, stato e documento canonico.
6. Mantenere separati test storici, test CI, audit sorgente e verifiche runtime live.

**Conclusione:** la convergenza documentale è **completa per il corpus di fonti disponibile e revisionato**. Il lavoro tecnico resta parziale: migrazione di codice, implementazione dei servizi e verifiche runtime sono workstream distinti e non riaprono la migrazione documentale.
