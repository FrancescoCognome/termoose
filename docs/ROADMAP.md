# Roadmap

**Stato:** CANONICO

## Piano esecutivo corrente

Questa sezione governa le priorità e i gate correnti. Gli audit e le roadmap datate conservano la provenienza storica e non prevalgono sullo stato live. Il [modello di rischio](THREAT_MODEL.md) definisce la priorità di prevenzione degli errori; non apre gate runtime.

## Priorità operative correnti — 25 dicembre 2026

**P0 — F8 chiusa; preservare le evidenze senza ampliare i gate.** L'issue #197 è chiusa. F7 è integrata in `main`; il rapporto G5 definitivo post-F7 è stato acquisito da GLM: criteri PIANO-U1 raggiunti e 7/7 metriche a obiettivo, con limiti e riserve non bloccanti registrati nell'issue #197. La rotazione TAB e i controlli post-rotazione sono stati completati: READ verificato via GraphQL queue e Contents API; PUBLISHER verificato con letture API e pubblicazione/read-back della receipt B2. La prova B2 manuale su Android ha eseguito esclusivamente il blob fixed-byte approvato e la receipt è stata riletta da GitHub. La cronologia eventi GitHub della PR #209 registra `unlabeled` per `tab:ready` dopo la receipt: è evidenza dell'evento, non un GET indipendente dello stato della label. B3 resta l'audit read-only su #204 con esito `findings`, non `clean`.

La documentazione F8 è stata riconciliata con il merge della PR #210; la CI PR e post-merge sono verificate. Il proprietario ha deciso di conservare i due report unici nel branch `audit/codebase-bridge-reports-2026-12-17`, senza ulteriore pubblicazione, integrazione o cancellazione. I branch residui sono classificati nell'issue #197: non integrare branch storici/duplicati né riprodurre materiale legacy del router. La pulizia dei riferimenti residui resta subordinata alla classificazione, alla conservazione delle evidenze e all'autorizzazione esplicita del proprietario. L'eventuale indisponibilità di `delete-ref` in una specifica integrazione è un limite dello strumento, non un divieto generale del repository; usare soltanto capacità GitHub autorizzate, senza aggirare i controlli. Questa PR non autorizza cancellazioni.

**Limite noto di governance (verificato il 24 dicembre 2026):** il repository è pubblico; `main` non ha branch protection né ruleset e GitHub consente merge commit, squash e rebase, mentre `CONTRIBUTING.md` prescrive merge commit e D-026 vieta la scrittura diretta su `main`. La configurazione non impone quindi tutte le regole documentate. Nessuna impostazione viene modificata da questa PR: ogni intervento di governance richiede una decisione esplicita del proprietario. G-EXEC (CI GitHub per test delle PR reali) e G-REPO (nessuna rinomina del repository in questa fase) sono decisioni già prese. Termux Vault resta facoltativo e non blocca F8.

**P0 parallelo — mantenere il bridge limitato e verificabile.** Le prove fixed-byte su #173, #203 e #209 non aprono i gate generali, non attestano un dispatcher generale e non sostituiscono isolamento OS/egress. B3 resta un audit read-only con esito `findings`, non `clean`. Nessun polling, dispatch automatico, codice PR arbitrario o Goose è autorizzato.

**P0 parallelo — contenimento degli errori operativi.** Mantenere preflight, dry-run, autorizzazioni graduate, conferme per le operazioni distruttive, backup/rollback, idempotenza, recovery, timeout e audit. Input remoti e dipendenze restano non attendibili. Il modello canonico è [THREAT_MODEL.md](THREAT_MODEL.md).

**Stato del primo cluster B/C:**
- L'hardening della milestone B1/B2 è avanzato con la PR #214, ma ciò non equivale al completamento del cluster operativo.
- Il catalogo `pr_cluster_operations.py` registra quattro ID non mutativi: `snapshot`, `prepare_audit`, `audit_trusted` e `reconcile_receipt`. Tutti hanno `dispatch_enabled=False`; `snapshot` e `reconcile_receipt` sono `metadata_only`, mentre `prepare_audit` e `audit_trusted` sono `implemented_readonly_local`. I tre ID mutativi `publish_receipt`, `dequeue_ready` e `requeue_ready` non sono registrati.
- Le PR #222, #226, #228, #230, #232, #241, #243 e #245 sono integrate in `main`. #241 integra il consumer locale audit-only e il lease multi-stage; #243 separa preflight PR-pinned e materializzazione workspace; #245 aggiorna il consumer per invocare direttamente le due fasi sotto lo stesso lease HOME. CI #3198/#3199 e #3203/#3205 sono PASSED sulle rispettive head/merge esatte. La CI post-merge #3205 è PASSED sulla main `65640665729704f94473b547e2fabf4aef9d86ff` (787 test TAB offline sulla head PR #245, oltre a repository validation, 28 test documentazione e 111 router). Nessuna di queste tranche abilita grant persistente, dispatch, polling o publisher; il grant, il consumo atomico e il dispatcher restano da implementare.
- La PR #214 non è stata installata né testata su Termux; `trusted-git.json` non è stato predisposto. Il verifier non è quindi dichiarato pronto all'uso sul dispositivo.

**Stato del percorso implementato:**
- PR intake per PR draft `tab:ready`, validazione repository/base/head SHA e worktree detached: implementati; non costituiscono un dispatcher generale.
- Auditor read-only trusted R3.5.4: installato e verificato su Termux in profilo audit-only; resta inattivo salvo invocazione manuale autorizzata.
- Profili generali repo-validation/router/TAB tests: hard-disabled dal kill switch locale statico. Ambiente ridotto e worktree non sono sandbox OS; l'egress generale deve essere isolato prima di ogni ampliamento.
- Publisher verifier: receipt redatte, PAT publisher distinto dal read/fetch, allowlist applicativa locale e read-back; il permesso GitHub `Issues: write` resta repository-wide.
- Android companion bridge: operazioni fixed-purpose `status` e `isolated_probe`; distinto dal bridge GitHub–Termux.
- Goose è facoltativo e hard-disabled; i gate legacy restano separati e chiusi.

**Consuntivo F8 e passaggio al primo cluster TAB:**
1. F8 è stata chiusa nell'issue [#197](https://github.com/FrancescoCognome/termoose/issues/197) il 24 dicembre 2026. Le evidenze storiche restano conservate nel branch dedicato e non vengono ripubblicate.
2. Dopo la chiusura di F8, il proprietario ha autorizzato una PR dedicata di hardening mirato del verifier. La [PR #214](https://github.com/FrancescoCognome/termoose/pull/214) è stata unita con merge commit `ce66214544ee16b2fc10c84c72a2a47a2c60a0c9`; la head verificata era `1bdcf8f824ab6a17b69db4eba94b7c1eb0b5643b`.
3. La CI #3022 / run `51609638015` è **completed / success** sulla head esatta della PR. Il corpo PR e la review GLM riportano 560 test TAB offline superati; non è una prova Termux. Il merge commit è verificato da GitHub.
4. Il lavoro hardening B ha aggiunto preflight tree bounded, fetch/worktree e auditor con budget, pinning del binario Git e verifica d'identità del report. Restano esplicitamente aperti: provenance completa del pacchetto Git e helper/librerie, retention massima worktree, grant locale monouso, receipt-only publisher, registry runtime dei sette operation ID, same-UID/egress e prova Termux.
5. Il primo cluster B/C dispone ora di consumer locale audit-only e confine preflight/materializzazione integrati. Il prossimo incremento tecnico è la definizione e implementazione del grant persistente/claim durevole, ma soltanto dopo le decisioni separate su storage, clock/boot identity, recovery e UX di conferma. Dispatcher, polling, publisher e mutazioni GitHub restano esclusi.
6. La [PR #216](https://github.com/FrancescoCognome/termoose/pull/216) è stata unita in `main` il 24 dicembre 2026 con merge commit `900ad06c36af9ffa728f794a32a8cf880bae6d4a`. I contratti request/receipt chiusi, gli esempi sintetici e i test mock/offline sono integrati, ma restano proposte non consumate da un runtime.
7. La [PR #217](https://github.com/FrancescoCognome/termoose/pull/217) ha completato la specifica mock/offline della correlazione request/receipt e del grant monouso; è integrata in `main` con merge commit `2150ea11cf3e7cdb88cf5d672ed5a6fe85b5cb2a`. La specifica non approva TTL, storage, clock, recovery o grant runtime.
8. La PR #218 ha integrato `coordination/worker/pr_cluster_protocol.py`: parsing JSON senza chiavi duplicate e correlazione pura request/receipt, senza I/O, credenziali, rete, autorizzazioni o dispatch. Merge commit `165b521f6aba6c48787d3e06e3995277b892de85`; CI PR #3052 e post-merge #3053 **completed/success** sulla head/merge esatti. Questo helper non valida autonomamente gli schemi, non autentica la receipt e non prova l'esecuzione locale.
9. La PR #220 ha integrato il catalogo metadata-only e non dispatchable dei primi tre ID; la PR #221 ha estratto la validazione pura dell'audit e CI #3060 ha superato 28 test documentazione, 111 router e 608 TAB offline sulla head esatta.
10. La PR #222 ha integrato lo stage read-only per lo snapshot PR, senza selezione automatica né nuove autorizzazioni; CI #3063 è PASSED sulla head esatta (28 documentazione, 111 router, 612 TAB offline), merge commit `1df3c2f5e142eed67350619160daab2a13c02cf4`.
11. La PR #226 ha integrato lo stage read-only `tab.pr.prepare_audit.v1` (`pr_cluster_prepare.py`) con merge commit `9b058389ccd410cf4c1e7b263c734714d3b4c639`; CI #51794391072 è PASSED sulla head esatta (28 documentazione, 111 router, 641 coordination). Lo stage usa GitHub GET-only ma crea una workspace privata locale bounded; riusa la catena d'identità, verifica tree/pin Git/preflight auditor, confina il token READ al fetch e restituisce una receipt sanitizzata. Non esegue codice PR e non apre dispatch.
12. La PR #228 ha integrato `tab.pr.audit_trusted.v1` (`pr_cluster_audit_stage.py`) con merge commit `9563532befa6c6755b257eff1768c9ed005293da`; CI #51801014305 è PASSED sulla head esatta `2cb73775655c2c34b7360717ed597f1d71b1075e` (25 test specifici e suite repository/docs/router/TAB). Lo stage verifica una workspace già preparata senza fetch, accesso GitHub o credenziali, riusa il verificatore read-only della worktree, controlla mirror/pin/auditor e valida l'identità del report. Compatibilità Termux e installazione restano non verificate.
13. La PR #230 ha integrato il trasporto receipt v1 (envelope canonico, marker, parser, schema e correlazione) con head `52c2a85d33a7ae7f506e133e75ca36f5070fa710`; CI #51809181388 è PASSED sulla head esatta (21 test specifici; 691 TAB offline). Non ha introdotto un publisher.
14. La PR #232 ha integrato il read-back GET-only anonimo bounded con merge commit `d295c8bb5f5afdd58337e9e2864a93c70e7a8788`; CI #51812097197 è PASSED sulla head esatta `aeb835a69902d154c32a7adf384897c0d518f14f`. Limiti: cinque pagine, 100 commenti per pagina, 1 MiB per risposta e 5 MiB totali; nessun token, Authorization, redirect, retry o mutazione. La paginazione non è atomica e la provenienza resta `self-reported`.
15. La PR #233 ha riconciliato la documentazione del cluster dopo le integrazioni #228, #230 e #232; merge commit `95ff9f5a76da501231358e6b4eb75a1e84db8ae7`, CI #51815994843 PASSED sulla head esatta. La tranche è documentale: non ha modificato capability runtime né aperto gate.
16. Il grant in-memory in `tests/coordination/test_tab_pr_cluster_protocol.py` è soltanto un modello test-side. Il consumer locale audit-only è integrato ma non crea/consuma grant e non è collegato a dispatcher; non esiste un registry dispatchable. Nessun polling, dispatch automatico, codice PR arbitrario, Goose o modifica del dispositivo è autorizzato.
17. La PR #243 ha integrato l'opzione B: `preflight_pinned_request()` esegue snapshot/tree bounded, pin Git e doctor/self-test senza token READ, fetch Git o workspace PR; `materialize_prepared_workspace()` legge il token e crea la workspace soltanto dopo un preflight tipizzato, coerente e legato allo stesso HOME. `prepare_audit_workspace()` resta wrapper compatibile sotto un lease HOME unico. Merge commit `ad8bb0a4a4a875ada69175393e8a764e674aaecb`; CI PR #3198 PASSED sulla head esatta (28 documentazione, 111 router, 786 TAB offline). CI post-merge #3199 è PASSED sulla head `main` `ad8bb0a4a4a875ada69175393e8a764e674aaecb`. Nessun test Termux è stato eseguito; nessun grant/ledger/SQLite/clock/dispatcher/polling/publisher/Goose/device change è stato introdotto.
18. La PR #245 ha aggiornato `run_audit_only_cluster()` per usare direttamente `preflight_pinned_request()` e `materialize_prepared_workspace()` sotto lo stesso lease HOME; un preflight bloccato non legge il token e non materializza la workspace. Merge commit `65640665729704f94473b547e2fabf4aef9d86ff`; CI PR #3203 PASSED sulla head `104af61012a8fdea77f949d4a91223d76c1ba5d0` (28 documentazione, 111 router, 787 TAB offline) e CI post-merge #3205 PASSED sulla main esatta. Nessuna verifica Termux, grant persistente, ledger, TTL runtime, clock, recovery, dispatcher, polling, publisher, Goose o modifica device è implicata.

**Gate minimi non negoziabili:** task e codice PR non sono autorizzazioni; verificare repository, identità, schema, SHA e scope; ogni operazione deve corrispondere a un `operation ID` esplicitamente allowlisted con parametri validati e risorse autorizzate; nessuna shell/argv/script arbitrari remoti; credenziali non ereditate dai processi figli; timeout e output cap; report minimizzati; publisher separato; nessun deployment o modifica dispositivo automatica.

La roadmap del Read-Only Auditor governa il solo componente auditor. Goose resta opzionale e differito.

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
- Integrare soltanto sul confine di egress verso provider remoti, non nel percorso locale utente→modello.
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

Agentic File Search locale, RAG con provenance, wiki strutturata (SiYuan/Graphify da valutare), Mirage per fonti di conoscenza autorizzate, ciclo errore-diagnosi-patch-test-formalizzazione.

## Fase 6 — Prompt, lingua e collaborazione

Prompt Manager statico e misurato, poi dinamico; Language Manager con benchmark; Conversation Manager con fork/stato; Council selettivo e verifiche indipendenti.

## Fase 7 — TermSearch

Aggregatore hybrid AILO + motori web + Qwen 3.5 0.8B + dossier con fonti, secondo le decisioni del progetto.

## Proposta trasversale — Runtime Liara e integrazioni personali

La proposta consolidata, che riunisce diagnosi storica, design di compatibilità, integrazione e piano di test, è in [LIARA.md](LIARA.md). È una direzione candidata, non una fase già avviata.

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

L'analisi dei difetti, il design di compatibilità e il protocollo di test sono consolidati in [LIARA.md](LIARA.md), tracciati nell'[issue #13](https://github.com/FrancescoCognome/termoose/issues/13).

Sequenza obbligatoria: completare Fase 0 documentale (contratto GGUF, prompt, catalogo e provenienza); verificare inventario Termux e memoria senza modifiche; eseguire T0 caricabilità/stabilità; soltanto dopo T1-T8 con tool mock e dati sintetici. Nessuna scrittura reale agenda/Mindwtr durante i benchmark. Un prototipo Node.js isolato è ammesso solo dopo i criteri di accettazione. Nessuna scrittura agenda deve dipendere da parametri Liara non validati e non verificati rispetto al messaggio originale.

## Criteri di avanzamento

Servono test ripetibili, esito verificato, limiti noti, rollback, documentazione aggiornata e separazione tra stato runtime e repository.