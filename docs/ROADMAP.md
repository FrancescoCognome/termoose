# Roadmap

## Piano esecutivo corrente

Questa sezione governa le priorità e i gate correnti. Gli audit e le roadmap datate conservano la provenienza storica e non prevalgono sullo stato live. Il [modello di rischio](THREAT_MODEL.md) definisce la priorità di prevenzione degli errori; non apre gate runtime.

## Priorità operative correnti — 18 dicembre 2026

**P0 — ciclo GitHub → Termux → GitHub e hardening.** Proseguire il bridge deterministico sul commit GitHub esatto, con operazioni locali allowlisted e risultati legati agli SHA. Il round-trip è dimostrato soltanto per lo smoke manuale fixed-byte della PR #173; non equivale a esecuzione arbitraria o dispatch generale.

**P0 parallelo — contenimento degli errori operativi.** Prevenire operazioni non volute, target o parametri errati, duplicazioni, stati parziali, perdita di dati ed effetti collaterali. Applicare preflight, dry-run, autorizzazioni graduate, conferme per le operazioni distruttive, backup/rollback, idempotenza, recovery, timeout e audit. La difesa contro un attaccante determinato same-UID non è il requisito primario, ma il rischio residuo resta esplicito; input remoti e dipendenze restano non attendibili. Il modello canonico è [THREAT_MODEL.md](THREAT_MODEL.md).

**P0 parallelo — pulizia del repository.** Riconciliare le fonti canoniche, inventariare e classificare codice/documenti, ridurre duplicazioni e verificare privacy/manifest. La pulizia cresce di priorità insieme all'hardening: non è un'attività cosmetica né un motivo per introdurre refactor estesi senza prove. Il piano operativo è [REPOSITORY_HYGIENE_PLAN.md](REPOSITORY_HYGIENE_PLAN.md).

**Stato osservato del codice candidato:**
- PR intake GraphQL per PR draft `tab:ready`, validazione repository/base/head SHA e worktree detached: implementati; la prova Termux della PR #173 è limitata allo smoke fixed-byte manuale, non al verifier generale.
- Auditor read-only trusted R3.5.4: installato e verificato su Termux con inventory/hash, doctor e self-test audit-only; resta inattivo e non è stato autorizzato un audit di checkout reale.
- Profili fissi repo-validation/router/TAB tests: codice presente ma ora hard-disabled da un kill switch locale statico; i flag CLI da soli non possono aprire il gate. Dopo l'apertura eseguiranno codice del commit PR sotto lo stesso UID Termux; ambiente ridotto e worktree non sono sandbox OS, e l'egress generale deve essere isolato.
- Publisher verifier: commento/label redatti; PAT publisher distinto dal read/fetch. Non carica artefatti. La receipt dello smoke manuale #173 è un percorso fixed-purpose distinto. La candidata #181 aggiunge l'allowlist locale delle richieste API, il cleanup post-receipt con riconciliazione delle DELETE/POST ambigue e la persistenza del marker tramite fsync dei parent; resta non integrata e non prova i permessi live.
- Android companion bridge: solo operazioni fixed-purpose `status` e `isolated_probe`; non è l'execution bridge GitHub–Termux.
- Goose: facoltativo e differito; i gate legacy restano separati e chiusi.

**Sequenza di consegna:**
1. Completare la review tecnica della PR consolidata #181, candidata a sostituire #174 + #179; le PR sorgente restano aperte e non vanno unite separatamente. Mantenere distinti test mock/offline e prove reali.
2. Continuare la riconciliazione documentale H0 e avviare l'inventario H1 del [piano di pulizia](REPOSITORY_HYGIENE_PLAN.md).
3. Consolidare il contratto operation ID/parametri e il dispatcher trusted, senza ampliare le capability dello smoke fixed-byte.
4. Proseguire l'hardening: autorizzazione, separazione credenziali, fail-closed, recovery, isolamento OS ed egress.
5. Valutare prove successive soltanto con scope, gate e autorizzazione espliciti; artefatti, polling e dispatch generali restano separati.

**Gate minimi non negoziabili:** task e codice PR non sono autorizzazioni; schema/SHA/policy/scope verificati; operation ID allowlisted; nessuna shell/argv/script arbitrari remoti; credenziali non ereditate dai processi figli; timeout/output cap; report minimizzati; publisher separato; nessun merge, push a `main`, deployment o modifica dispositivo automatica.

La [roadmap del Read-Only Auditor](TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md) resta valida per il solo componente auditor e i suoi gate; non governa più da sola la priorità complessiva TAB. Goose resta opzionale e differito.

## Workstream Second Brain / Agent Intelligence — dipendenza da SB/KB

Questo workstream è architetturale e non modifica la priorità operativa P0 del bridge GitHub–Termux. La progettazione SB/KB deve precedere l'integrazione HarnessMM; non è necessario completare ogni funzionalità futura della KB, ma devono essere stabili i confini e i contratti minimi.

Sequenza proposta:
1. Consolidare la progettazione SB/KB: ICM, modello canonico, provenienza, versioning, governance e responsabilità del Knowledge Manager.
2. Definire e stabilizzare il contratto RAG e il Context Assembly, senza fissare prematuramente backend o modelli non ancora validati.
3. Stabilizzare i contratti agentici indipendenti da HarnessMM: Context Provider, Knowledge Reference, Execution Context, Tool Catalog e Execution Receipt.
4. Validare tali contratti con fixture e dispatcher mock. Questo prototipo sintetico non entra nei loop agentici reali.
5. Valutare HarnessMM upstream senza fork, fissando commit, licenza, packaging e test di compatibilità.
6. Prototipare prima l'adapter Mercury, dopo aver verificato il punto pre-modello e il dispatcher; progettare separatamente l'adapter Goose, subordinato alla disponibilità di un hook pre-dispatch stabile.
7. Eseguire benchmark separati per agente e famiglia di task. RSI resta disabilitato fino a un protocollo authoring/validation/test rigoroso e a un'autorizzazione specifica.

**Gate:** nessuna integrazione reale prima dei contratti stabili; nessuna callback senza dispatcher host; nessun bypass di policy o approvazioni; nessuna condivisione implicita tra agenti; nessun collegamento a TAB; nessuna promozione automatica di EDG/receipt nella KB.

## Regola

La roadmap è una sequenza di fasi con gate di verifica. Non implica che una fase sia conclusa in runtime. Bridge, hardening e pulizia repository sono priorità parallele: la pulizia documentale e l'inventario possono procedere subito, mentre refactor strutturali devono seguire l'analisi dei consumer e i test. Nessuna fase abilita automaticamente polling, dispatch o esecuzione remota.

## Fase -1 — Fondazioni del repository

- Adottare il monorepo modulare e fissare confini tra apps, packages, integrations e deploy.
- Separare codice proprietario da progetti esterni; definire adapter e contratti versionati.
- Stabilire configurazioni per ambiente, test sintetici e procedure di deployment/rollback.
- Migrare componenti solo dopo confronto con sorgenti live e test di regressione.

**Gate:** struttura e convenzioni documentate; CI valida manifest e sorgenti; nessuna promozione di snapshot storici senza verifica.

## Fase 0 — Baseline e audit

- Inventario runtime Termux, router, Goose, provider, porte, processi e script.
- Mappa dei flussi dati: richiesta, tool call, output, log, file e risposte.
- Verifica ZDR per ogni provider remoto.
- Verifica filtri/redazioni già presenti.
- Definizione dati da anonimizzare e casi di trasformazione reversibile.

**Gate:** mappa flussi e test baseline riproducibili.

## Fase 1 — Rizzo-PII

- Valutare runtime e interfaccia HTTP.
- Definire policy per dati personali e tecnici.
- Integrare nel punto corretto del percorso remoto, non tra utente e Kai.
- Preservare mapping locale solo se necessario e protetto.
- Testare falsi positivi/negativi, numeri, nomi, percorsi e codice.
- Verificare che log/errori non reintroducano dati originali.

**Gate:** test automatici e prova end-to-end con dati sintetici.

## Fase 2 — Uso quotidiano e osservabilità

- Comandi status/stop/avvio e controllo processi.
- Cold start, timeout, wake lock e processi orfani.
- Metriche router/modelli.
- Regressione guardia sicurezza, streaming e conferme.
- Analisi log d1 shadow e promozione graduale delle decisioni validate.

**Gate:** sessioni ripetibili e recovery documentato.

## Fase 3 — Offline/notturno e senior locale

- Preparare Spark-X2.6-4B e script di avvio/stop.
- Benchmark MiniCPM vs Spark e candidati.
- Policy offline e degradazione senza rete.
- Copertura guardia anche per streaming.
- Non caricare modelli pesanti oltre il budget RAM.

**Gate:** task offline verificati con rollback.

## Fase 4 — Specialisti

Integrare agenda, AILO, traduzione, matematica, embedding e altri specialisti secondo casi d'uso reali. Ogni integrazione richiede contratto API, preset, test e fallback.

## Fase 5 — Knowledge Base e autosufficienza

Agentic File Search locale, RAG con provenance, wiki strutturata (SiYuan/Graphify da valutare), Mirage per conoscenze Goose/Kai, ciclo errore-diagnosi-patch-test-formalizzazione.

## Fase 6 — Prompt, lingua e collaborazione

Prompt Manager statico e misurato, poi dinamico; Language Manager con benchmark; Conversation Manager con fork/stato; Council selettivo e verifiche indipendenti.

## Fase 7 — TermSearch

Aggregatore hybrid AILO + motori web + Qwen 3.5 0.8B + dossier con fonti, secondo le decisioni del progetto.

## Proposta trasversale — Runtime Liara e integrazioni personali

La proposta generale è in [LIARA_INTEGRATION_PROPOSAL.md](LIARA_INTEGRATION_PROPOSAL.md); la progettazione teorica di recupero è in [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md), mentre l'analisi delle prove storiche è in [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md) e il protocollo ripetibile è in [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md). È una direzione candidata, non una fase già avviata.

Ordine di dipendenze suggerito:
1. Runtime compatibile Liara-EuroLLM-1.7B: catalogo tool unico, ChatML, `# Tools`, `<tool_call>`/`<tool_response>`, loop ReAct, validazione e security/consent gate.
2. Agenda Android + Mindwtr.
3. Filesystem confinato e strumenti documentali.
4. Memoria personale cifrata e con provenienza.
5. MCP dinamico con allowlist e isolamento.
6. Email IMAP/SMTP con invio subordinato a conferma.
7. RAG documentale distinta dalla memoria personale.
8. Visione locale come estensione indipendente.

STT, VAD e TTS sono esplicitamente fuori ambito. L'implementazione resta subordinata a test di compatibilità, sicurezza, privacy e Termux; non si importa né vendorizza l'app Liara.

## Lavoro specifico su Liara

L'analisi dei difetti, la progettazione teorica e il protocollo di test sono in [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md), [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md) e [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md), tracciati nell'[issue #13](https://github.com/FrancescoCognome/termoose/issues/13).

Sequenza obbligatoria: completare Fase 0 documentale (contratto GGUF, prompt, catalogo e provenienza); verificare inventario Termux e memoria senza modifiche; eseguire T0 caricabilità/stabilità; soltanto dopo T1-T8 con tool mock e dati sintetici. Nessuna scrittura reale agenda/Mindwtr durante i benchmark. Un prototipo Node.js isolato è ammesso solo dopo i criteri di accettazione. Nessuna scrittura agenda deve dipendere da parametri Liara non validati e non verificati rispetto al messaggio originale.

## Criteri di avanzamento

Servono test ripetibili, esito verificato, limiti noti, rollback, documentazione aggiornata e separazione tra stato runtime e repository.