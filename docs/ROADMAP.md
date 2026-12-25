# Roadmap

**Stato:** CANONICO

## Piano esecutivo corrente

Questa sezione governa le priorità e i gate correnti. Gli audit e le roadmap datate conservano la provenienza storica e non prevalgono sullo stato live. Il [modello di rischio](THREAT_MODEL.md) definisce la priorità di prevenzione degli errori; non apre gate runtime.

## Priorità operative correnti — 24 dicembre 2026

**P0 — F8 chiusa; preservare le evidenze senza ampliare i gate.** L'issue #197 è chiusa. F7 è integrata in `main`; il rapporto G5 definitivo post-F7 è stato acquisito da GLM: criteri PIANO-U1 raggiunti e 7/7 metriche a obiettivo, con limiti e riserve non bloccanti registrati nell'issue #197. La rotazione TAB e i controlli post-rotazione sono stati completati: READ verificato via GraphQL queue e Contents API; PUBLISHER verificato con letture API e pubblicazione/read-back della receipt B2. La prova B2 manuale su Android ha eseguito esclusivamente il blob fixed-byte approvato e la receipt è stata riletta da GitHub. La cronologia eventi GitHub della PR #209 registra `unlabeled` per `tab:ready` dopo la receipt: è evidenza dell'evento, non un GET indipendente dello stato della label. B3 resta l'audit read-only su #204 con esito `findings`, non `clean`.

La documentazione F8 è stata riconciliata con il merge della PR #210; la CI PR e post-merge sono verificate. Il proprietario ha deciso di conservare i due report unici nel branch `audit/codebase-bridge-reports-2026-12-17`, senza ulteriore pubblicazione, integrazione o cancellazione. I branch residui sono classificati nell'issue #197: non integrare branch storici/duplicati né riprodurre materiale legacy del router. La pulizia dei riferimenti residui resta subordinata alla classificazione, alla conservazione delle evidenze e all'autorizzazione esplicita del proprietario. L'eventuale indisponibilità di `delete-ref` in una specifica integrazione è un limite dello strumento, non un divieto generale del repository; usare soltanto capacità GitHub autorizzate, senza aggirare i controlli. Questa PR non autorizza cancellazioni.

**Limite noto di governance (verificato il 24 dicembre 2026):** il repository è pubblico; `main` non ha branch protection né ruleset e GitHub consente merge commit, squash e rebase, mentre `CONTRIBUTING.md` prescrive merge commit e D-026 vieta la scrittura diretta su `main`. La configurazione non impone quindi tutte le regole documentate. Nessuna impostazione viene modificata da questa PR: ogni intervento di governance richiede una decisione esplicita del proprietario. G-EXEC (CI GitHub per test delle PR reali) e G-REPO (nessuna rinomina del repository in questa fase) sono decisioni già prese. Termux Vault resta facoltativo e non blocca F8.

**P0 parallelo — mantenere il bridge limitato e verificabile.** Le prove fixed-byte su #173, #203 e #209 non aprono i gate generali, non attestano un dispatcher generale e non sostituiscono isolamento OS/egress. B3 resta un audit read-only con esito `findings`, non `clean`. Nessun polling, dispatch automatico, codice PR arbitrario o Goose è autorizzato.

**P0 parallelo — contenimento degli errori operativi.** Mantenere preflight, dry-run, autorizzazioni graduate, conferme per le operazioni distruttive, backup/rollback, idempotenza, recovery, timeout e audit. Input remoti e dipendenze restano non attendibili. Il modello canonico è [THREAT_MODEL.md](THREAT_MODEL.md).

**Stato del primo cluster B/C:**
- L'hardening della milestone B1/B2 è avanzato con la PR #214, ma ciò non equivale al completamento del cluster operativo.
- La PR #220 ha integrato un catalogo descrittivo immutabile per i primi tre operation ID non mutativi; la voce `prepare_audit` e `audit_trusted` registrano ora gli stage locali implementati, sempre con `dispatch_enabled=False`; `snapshot` resta `metadata_only`. I quattro ID di pubblicazione/reconcile/label non sono registrati.
- Lo stage snapshot read-only #222 è integrato in `main`; lo stage read-only `prepare_audit` (`pr_cluster_prepare.py`) è implementato con test mock/offline, senza grant né dispatch. L'handler `audit_trusted`, il grant persistente, il consumo atomico, il receipt-only publisher e il reconcile GET-only non sono implementati; gli stage e gli helper puri #218/#221 non costituiscono un consumer operativo.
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
5. Il prossimo incremento autorizzato è la specifica e la validazione mock/offline del primo cluster B/C, senza implementare ancora grant/arming, dispatcher generale, mutazioni GitHub o pubblicazione automatica. La durata del grant, D-1/D-2/D-3/D-5/D-6 e l'accettazione del rischio same-UID/egress restano decisioni separate del proprietario.
6. La [PR #216](https://github.com/FrancescoCognome/termoose/pull/216) è stata unita in `main` il 24 dicembre 2026 con merge commit `900ad06c36af9ffa728f794a32a8cf880bae6d4a`. I contratti request/receipt chiusi, gli esempi sintetici e i test mock/offline sono integrati, ma restano proposte non consumate da un runtime.
7. La [PR #217](https://github.com/FrancescoCognome/termoose/pull/217) ha completato la specifica mock/offline della correlazione request/receipt e del grant monouso; è integrata in `main` con merge commit `2150ea11cf3e7cdb88cf5d672ed5a6fe85b5cb2a`. La specifica non approva TTL, storage, clock, recovery o grant runtime.
8. La PR #218 ha integrato `coordination/worker/pr_cluster_protocol.py`: parsing JSON senza chiavi duplicate e correlazione pura request/receipt, senza I/O, credenziali, rete, autorizzazioni o dispatch. Merge commit `165b521f6aba6c48787d3e06e3995277b892de85`; CI PR #3052 e post-merge #3053 **completed/success** sulla head/merge esatti. Questo helper non valida autonomamente gli schemi, non autentica la receipt e non prova l'esecuzione locale.
9. La PR #220 ha integrato `pr_cluster_operations.py`, catalogo metadata-only e non dispatchable dei primi tre ID. La PR #221 ha estratto in `pr_cluster_audit.py` la verifica pura di identità SHA e coerenza report/exit-code; CI #3060 ha superato 28 test documentazione, 111 router e 608 TAB offline sulla head esatta. La PR #222 estrae il confine read-only per lo snapshot PR, senza selezione automatica né nuove autorizzazioni; CI è in attesa. Non esistono ancora handler dispatchable, grant, dispatcher o capability runtime.
10. Lo stage read-only `tab.pr.prepare_audit.v1` (`coordination/worker/pr_cluster_prepare.py`) è implementato con test mock/offline: selezione esplicita di una sola PR con repository, numero e SHA fissati, catena di identità esistente riusata senza una seconda via, GitHub GET-only con client anonimo, tree bounded verificato prima del fetch, preflight del pin Git trusted e dell'auditor audit-only, token READ letto solo per il fetch trusted e scartato su ogni percorso, workspace privata detached sul commit esatto con verifica di HEAD detached anche sul riuso, lock di invocazione HOME estratto in `pr_cluster_lock.py` e risultato strutturato sanitizzato legato agli SHA. Nessun grant, dispatcher, consumer, publisher o mutazione label; nessuna esecuzione di codice PR né prova Termux. Lo stato CI della tranche è riportato nella PR dedicata; il verifier CLI monolitico non è stato riscritto per usare lo stage.
11. La PR #226 ha integrato `prepare_audit` su main con CI #51794391072 PASSED sulla head esatta; la preparazione non abilita dispatch.\n12. La tranche `audit_trusted` è in sviluppo su branch dedicata: il nuovo stage verifica senza mutazioni la workspace già preparata, pin Git, mirror, auditor e identità del report; catalogo e documentazione sono aggiornati. Stato TESTED/CI ancora da determinare.\n13. Nessun polling, dispatch automatico, codice PR arbitrario, Goose o modifica del dispositivo è autorizzato. Ogni incremento resta in branch dedicata e PR draft; nessun merge è implicito.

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