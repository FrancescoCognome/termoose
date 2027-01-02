# Registro decisioni

**Stato:** CANONICO

**Baseline storica:** 27 novembre 2026; la base runtime catturata resta riferita al 22 novembre. Le decisioni più recenti prevalgono sulle note storiche.

**Interpretazione operativa corrente (17 dicembre 2026):** per TAB prevalgono D-026–D-029 e le schede canoniche in `docs/TAB/`. Il percorso standard non usa Goose: è opzionale e hard-disabled; `GOOSE_INVOCATION_GATE_PASSED` e `GOOSE_EXECUTION_GATE_PASSED` restano `False`. La sola esecuzione dimostrata è lo smoke manuale fixed-byte descritto in D-029 e in `docs/TAB/BRIDGE.md`; non dimostra esecuzione arbitraria, polling o dispatch generale. D-021/D-022 e le prime decisioni descrivono direzioni storiche, da leggere con i successivi aggiornamenti e gate. D-024 è sospesa. D-025 individua Termux principale come target, ma non apre da sola polling, dispatch, task execution o pubblicazione.

## Decisioni architetturali

| ID | Decisione | Stato |
|---|---|---|
| D-001 | Goose è l'agente operativo su Termux; i modelli decidono e Goose esegue | Storica; non descrive lo stato operativo corrente |
| D-002 | Orchestrazione probabilistica, esecuzione deterministica ove possibile | Consolidata |
| D-003 | d1 è decisore trasversale, non autorità di sicurezza | Consolidata |
| D-004 | Routing gerarchico con retry, cambio strategia, escalation e stop | Consolidata |
| D-005 | Prompt Manager con preset per modello, task, contesto e risorse | Consolidata |
| D-006 | Budget adattivo di input, output e workflow | Consolidata |
| D-007 | Language Manager: scegliere lingua in base a benchmark e costi | Consolidata |
| D-008 | Index-Translate non obbligatorio; traduzione selettiva | Consolidata |
| D-009 | Conversation Manager con fork e messaggi intermodello | Consolidata |
| D-010 | Council con modalità parallel, sequential, debate, review, specialist e consensus | Consolidata |
| D-011 | Council/fork selettivi, non default | Consolidata |
| D-012 | Knowledge base inizialmente focalizzata sull'ecosistema | Consolidata |
| D-013 | Soluzioni ricorrenti formalizzate in script/test/procedure | Consolidata |
| D-014 | Un solo modello pesante alla volta | Storica, da verificare |
| D-015 | TermSearch è una dipendenza esterna indipendente, con repository e lifecycle propri; non è il router operativo Goose | Consolidata |
| D-016 | TermSearch usa modalità hybrid e priorità Balanced iniziale, con Quick/Balanced/Deep | Consolidata |
| D-017 | TermSearch: d1-600M primario, d1-3B fallback; AILO italiano, Obsessive ricerca fattuale inglese, Qwen estrazione/sintesi | Decisione architetturale; implementazione parziale |
| D-018 | Repository Termoose come fonte del codice proprietario e monorepo modulare (dettagli nella sezione D-018) | Consolidata, 26-11-2026 |
| D-019 | Rizzo-PII: microservizio Python separato; implementazione differita (dettagli nella sezione D-019) | Decisione tecnica utente; servizio standalone testato storicamente, router non integrato |
| D-020 | Goose: renderer Markdown nativo in tempo reale, estetica ibrida (dettagli nella sezione D-020) | Design approvato dall'utente; non implementato |
| D-021 | Termoose Agent Bridge: coordinamento Git-native ChatGPT ↔ Goose, autonomia supervised e pubblicazione via PR | Approvata per progettazione V1-A; worker non implementato |
| D-022 | Goose resta l'esecutore locale su Termux, anche per gli audit; servizi esistenti non vengono ricollocati, accesso per capacità e task | Decisione storica; Goose è oggi opzionale e hard-disabled, con gate chiusi |
| D-024 | Percorso TAB/Goose nel profilo Android secondario (user 10), con grant locale separato; nessuna pretesa di sandbox interna a Termux | **Sospesa:** bootstrap ufficiale Termux non completabile nel profilo 10; nessun deployment o invocazione autorizzati |
| D-025 | Termux principale come executor early-alpha TAB, con rischio same-UID accettato e gate distinti | Approvata come destinazione operativa; non autorizza invocazioni o task reali |
| D-026 | Ciclo di verifica PR-driven guidato da ChatGPT, GitHub come fonte di verità e TAB come esecutore locale; Goose ausiliario opzionale | Direzione storica; superata come descrizione del percorso standard dai chiarimenti D-028/D-029 |
| D-027 | Automazione end-to-end GitHub ↔ Termux ↔ GitHub come priorità assoluta; hardening approfondito successivo al primo ciclo utile | Decisione utente, 15-12-2026; protezioni minime mantenute |
| D-028 | Execution bridge esegue il codice pubblicato al commit SHA esatto e restituisce output su GitHub; Goose differito | Decisione utente, 15-12-2026; non autorizza da sola attivazione o task execution |
| D-029 | Approved smoke manuale, limitato a una PR `tab:ready` e ai byte fixed-byte identificati dal blob SHA approvato; receipt redatta | Approvato e implementato; prova Termux ristretta, non autorizza codice arbitrario o dispatch generale |
| D-030 | Priorità al contenimento degli errori operativi; controlli proporzionati e rischio same-UID esplicito | Consolidata, 17-12-2026 |
| D-031 | Contratto minimale e fisso per il primo round-trip; nessun manifest remoto | Proposta approvata, 18-12-2026 |
| D-032 | PAT read/fetch e publisher separati, con privilegi minimi | Decisione architetturale; 23-12-2026: READ locale + GraphQL queue + Contents read PASSED; PUBLISHER locale + Issues read + Pull Requests read PASSED; `Issues: write` esercitato tramite pubblicazione allowlisted e read-back della receipt B2 su #209. Il permesso resta repository-wide; nessuna credenziale al processo figlio. |
| D-033 | Mercury Agent come agente personale complementare a Goose | Adozione documentale; non installato né attivato |
| D-034 | HarnessMM come capacità di Agent Intelligence per Goose e Mercury | Direzione architetturale approvata; nessuna integrazione runtime |
| D-035 | Segretar IA come identità corrente del progetto, con slug e identificatori tecnici separati | Decisione di identità; M2/M3/M4/M5 restano gate distinti |
| D-036 | Notex come dipendenza esterna indipendente, con deployment nativo Termux e routing governato da Segretar IA | Approvata dall'utente, 18-12-2026; pilot subordinato a build, auth, RAG e sicurezza; nessuna installazione o attivazione |
| D-037 | Audit credenziali proporzionato al rischio: controllo ordinario per default e approfondimento esplicito quando motivato | Approvata dall'utente, 28-12-2026; profili routine/deep, nessuna soppressione automatica e copertura dichiarata |

## TermSearch — dipendenza esterna indipendente

TermSearch è una dipendenza esterna indipendente di Segretar IA (precedentemente Termoose), con repository e ciclo di sviluppo propri; Segretar IA la integra tramite adapter e contratti, senza vendorizzarla né assorbirne il lifecycle. La sua responsabilità è ricerca web ibrida, aggregazione con provenienza e sintesi. Non sostituisce il router agentico Goose. Architettura fissata: hybrid, Balanced iniziale; repository https://github.com/DioNanos/termsearch. d1-omni-600M è il decisore primario e d1-3B il fallback. AILO-152M-v2-ITA prepara query italiane/Quick; Obsessive-1.7B è il ricercatore fattuale in inglese; Qwen3.5-0.8B estrae e sintetizza evidenze. Quick passa a Balanced se la revisione finale d1 è insufficiente; Balanced passa a Deep dopo il secondo round insufficiente; Deep non ha limite fisso e prosegue oltre tre tentativi se d1 lo ritiene utile. Le soglie d1 e i budget round/query restano parametri da validare.

## D-019 — Rizzo-PII: scelta tecnica, priorità e stato

Nella conversazione del 15–16 novembre l'utente ha scelto esplicitamente **l'opzione A: microservizio Python separato** per Rizzo-PII 0.3B, rimandandone l'implementazione a una fase successiva. La scelta è motivata dal fatto che Rizzo-PII è token classification, non un modello generativo GGUF per llama.cpp. L'opzione B basata su privacy-filter.cpp non è la direzione approvata.

Il 20 novembre la priorità è stata abbassata perché Groq risultava coperto da ZDR. La documentazione più recente ha poi rimesso al centro l'audit del percorso dati prima di implementare il filtro.

**Stato al 27 novembre:** decisione tecnica consolidata; il microservizio standalone ha test storici superati, ma il pacchetto d'integrazione non è stato installato e il router non ha una pipeline PII integrata. La cattura router del 26-11 mostra un adapter indipendente non importato dal router. Il test standalone non equivale a protezione egress.

ZDR non equivale ad anonimizzazione, non copre automaticamente provider diversi da Groq e non protegge i log locali. Prima dell'implementazione occorre completare l'audit di egress, provider, tool call e log. Dettagli ed evidenze: [PII_PIPELINE_AUDIT_2026-11-27.md](archive/PII_PIPELINE_AUDIT_2026-11-27.md).

**Audit sorgente aggiornato al 28 dicembre:** la revisione read-only di `apps/router/` sulla baseline `b9bdaa6` conferma che il percorso cloud inoltra la cronologia non-system e i campi top-level non filtrati senza uno stage PII. Le route locali hanno endpoint loopback predefiniti, ma la configurazione programmatica non impone il loopback per tutti gli endpoint locali. L'HTTP handler sopprime gli access log; i log stdout/stderr dei backend restano da verificare. Dettagli, copertura dei test e gate successivi: [audit egress 28-12](archive/ROUTER_EGRESS_PRIVACY_AUDIT_2026-12-28.md). Questo è un audit sorgente, non una prova runtime o una protezione implementata.

**Controllo transitorio — 2 gennaio 2027:** il dispatcher cloud richiede un `CloudPIIGate` fidato iniettato dall'applicazione e blocca l'egress con `503 PII_GATE_UNAVAILABLE` quando manca. Il gate deve preparare il payload pseudonimizzato e restituire un ripristinatore della risposta associato alla singola richiesta; errori di preparazione o ripristino falliscono chiusi. Il comportamento precedente senza gate è conservato soltanto tramite l'opt-in esplicito `allow_unprotected_cloud_egress=True` / `KAI_ALLOW_UNPROTECTED_CLOUD_EGRESS=1`. Questo controllo non implementa Rizzo-PII, non certifica la qualità del rilevamento e non chiude l'issue #314.

## D-018 — Repository proprietario e monorepo modulare

Il repository `FrancescoCognome/termoose` contiene il codice sviluppato direttamente per Segretar IA, i contratti, gli adapter, le configurazioni non segrete, i test e le procedure di deployment. Goose, TermSearch e gli altri progetti esterni mantengono repository e cicli di rilascio propri; Segretar IA li integra tramite adapter, senza vendorizzarli per default.

Si adotta un monorepo modulare: applicazioni in `apps/`, contratti in `packages/contracts/`, librerie condivise solo quando esiste riuso effettivo, adapter in `integrations/`, deployment in `deploy/` e test in `tests/`. Python e Node.js mantengono toolchain separate; i contratti tra runtime sono language-neutral. Termux è un target di deployment, non la fonte esclusiva del codice.

La decisione non autorizza la promozione automatica degli snapshot archiviati. Router e agenda saranno migrati solo dopo confronto con le sorgenti live, revisione, test e rollback. La struttura dettagliata è in `docs/REPOSITORY_STRUCTURE.md`.

## D-020 — Renderer Markdown Goose su Termux

Nella conversazione del 25 novembre l'utente ha scelto rendering in tempo reale e un'estetica ibrida, chiedendo di non mostrare i marcatori Markdown grezzi nel terminale. Figlet/Gangshit restano banner opzionali, non il motore di rendering. Il design è in `docs/archive/GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md`. La decisione non autorizza modifiche al binario attuale: prima servono sorgenti Goose 1.6.0, toolchain verificata, test streaming e rollback.


## Punti non congelati

Ruoli definitivi di Spark-X, Bonsai e LFM2.5; attivazione d1-3B; stack RAG/wiki/File Search; Mirage; schema chat fork/Council; benchmark linguistici; soglie e budget router. L'eventuale integrazione Kai ↔ router è una possibile estensione futura, fuori dal perimetro corrente.

## Regola

Ogni nuova decisione riporta data, motivazione, alternative, conseguenze, stato e documenti da aggiornare.

## D-021 — Termoose Agent Bridge (TAB)

Il 28 novembre 2026 l'utente ha approvato la progettazione di TAB con **autonomia supervised** e **pubblicazione tramite Pull Request**. Il repository Termoose funge da coda persistente e registro di task, stati e report tra ChatGPT e Goose su Termux. Goose e TermSearch mantengono repository e lifecycle separati.

La V1 è suddivisa in tranche: specifica/contratti; worker locale offline; Git adapter; adapter Goose; eventuale deployment rehearsal. Il worker non può modificare la propria policy, fare merge o push su `main`, né effettuare modifiche runtime. Ogni task è input non attendibile e non costituisce un'autorizzazione. Claim ambigui, errori e stati incoerenti sono fail-closed; nessun takeover automatico di claim orfani.

La prima tranche V1-A contiene design, protocollo, schema JSON e policy. Non introduce codice eseguibile, non installa servizi e non modifica Termux o Goose. Le fasi successive richiedono PR, test, revisione e autorizzazione distinta per qualunque attività sul dispositivo. Riferimento: [design TAB](archive/TERMOOSE_AGENT_BRIDGE_DESIGN.md) e [protocollo](../coordination/PROTOCOL.md).


## D-022 — Goose come esecutore locale su Termux

Il 28 novembre 2026 l'utente ha confermato che Goose deve restare il braccio esecutivo locale di Termoose su Termux e svolgere materialmente il lavoro delegato e gli audit. Non si trasferisce l'intero agente su un host esterno e non si ricollocano i servizi Termux già distribuiti per introdurre TAB.

L'accesso di Goose viene progettato per capacità e per singolo incarico: repository in branch dedicato; audit runtime inizialmente read-only; accesso ai servizi tramite adapter/API locali allowlist; operazioni mutative, dispositivo, rish/ADB e dati personali richiedono scope e autorizzazioni distinte. Gli audit producono evidenze minimizzate e non applicano automaticamente remediation.

Questa decisione definisce il ruolo e la collocazione di Goose, ma non autorizza accesso illimitato né esecuzione automatica non confinata di task remoti. Il gate di sicurezza Goose resta obbligatorio: versione/configurazione da verificare, profilo TAB separato, confine OS dimostrato oppure TAB Git-only, dry-run e test avversariali. L'accettazione del rischio non confinato richiede una decisione informata separata. Nessun deployment o cambiamento runtime è autorizzato.

Riferimento: [architettura Goose esecutore Termux](archive/GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md).


## D-023 — Modello di fiducia e modalità di esecuzione TAB (29 novembre 2026)

**Stato:** proposta architetturale documentata in PR draft; non sostituisce né modifica D-022.

Si distinguono tre modalità con gate separati: (1) TAB Git-only non esecutivo, che non invoca Goose né esegue codice dei task; (2) Goose usato manualmente dall'utente su Termux, che resta fuori dall'automazione TAB e non è considerato confinato; (3) invocazione automatica Goose da TAB, non abilitata finché non è dimostrato un confine OS su filesystem, processi, rete e risorse.

Le prove indipendenti del 29 novembre mostrano che il contesto Termux testato non crea i namespace richiesti da `unshare`; non si deduce l'assenza generale di supporto nel kernel. La strategia `unshare` è quindi esclusa per il contesto attuale. PRoot e profili separati sono mitigazioni, non sandbox.

**Percorso proposto:** completare TAB Git-only e valutare in parallelo executor confinati alternativi senza spostare i servizi Termoose. Un executor remoto resta un'opzione subordinata a decisione esplicita e possibile revisione di D-022. Nessuna installazione, deployment, invocazione Goose, modifica runtime o accettazione del rischio non confinato è autorizzata.

Riferimento: [modello di fiducia e piano TAB](archive/TAB_EXECUTION_TRUST_MODEL.md).


## D-024 — Goose automatico nel profilo Android secondario dedicato

Il 30 novembre 2026 l'utente ha approvato l'approccio pragmatico: usare l'utente Android secondario `termoose` (ID 10) come confine esterno per TAB/Goose, senza aggiungere FluxLinux, PRoot, Debian o altri livelli. Il profilo principale conserva Kai, i servizi Termux esistenti, i modelli e i dati personali. Il profilo 10 è destinato soltanto a Termux, Goose e TAB.

Questa scelta **non dichiara una sandbox per task**: Goose e le sue estensioni mantengono i permessi del processo Termux nel profilo 10, possono accedere ai file disponibili a quell'UID e dispongono della rete del profilo. Prompt, cwd, scope Git e timeout non sono confini OS. Il rischio residuo è limitato mantenendo il profilo 10 dedicato e senza dati personali o credenziali estranee ai task.

La policy locale indipendente mantiene `allow_goose_execution=false` per default e richiede `expected_android_user_id=10`; la pubblicazione necessita del grant distinto `allow_publication=true`. Nessun task remoto può modificare tali valori. Il primo rollout è one-shot: niente polling, retry automatici, takeover, merge o deployment.

La PR V1-AA implementa l'adapter e i test sintetici, ma non installa Termux/Goose nel profilo 10 e non li invoca. Prima dell'attivazione servono installazione/configurazione autorizzata, verifica UID/HOME, assenza di canali ADB/rish/Shevery, test di isolamento cross-user e un task sintetico sul dispositivo. Nessuna modifica runtime è autorizzata da questa decisione.

Dettagli operativi: [TAB_GOOSE_SECONDARY_USER_EXECUTOR.md](archive/TAB_GOOSE_SECONDARY_USER_EXECUTOR.md).


### Aggiornamento D-024 — 1 dicembre 2026

Il bootstrap ufficiale Termux nel profilo Android secondario ID 10 non è completabile; il percorso è documentato in [TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md](archive/TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md). D-024 è quindi sospesa e non costituisce un target di deployment valido. Non tentare workaround con copia del prefisso, symlink o fork non verificati.

Questa nota conserva la decisione storica del 1 dicembre, ma non costituisce più una descrizione dello stato operativo corrente. Le decisioni successive D-026–D-029 hanno spostato il percorso standard su un bridge GitHub–Termux non basato su Goose. Al 17 dicembre 2026 Goose è opzionale e hard-disabled: i gate di invocazione ed esecuzione restano chiusi e non sono autorizzate invocazioni automatiche da task remoti. La cronologia della decisione viene mantenuta per provenienza, non come autorizzazione attiva.


## D-025 — Termux principale come executor early-alpha TAB (7 dicembre 2026)

L'utente conferma come destinazione pratica per l'early alpha il **Termux principale già in uso**, accettando consapevolmente il rischio residuo same-UID. Sono escluse per questa linea Nix-on-Droid, FluxLinux, VM, PRoot, profili Android alternativi e runner remoti. D-024 resta sospesa: il bootstrap ufficiale Termux nel profilo Android secondario ID 10 non è completabile nel contesto documentato.

Questa decisione descrive la collocazione operativa e l'accettazione del rischio; **non dichiara Goose sandboxed** e non apre i gate del repository. GOOSE_INVOCATION_GATE_PASSED = False e GOOSE_EXECUTION_GATE_PASSED = False restano distinti e chiusi. La LocalPolicy mantiene allow_goose_execution=false e allow_publication=false per default; l'eventuale grant deve essere locale, esterno al checkout e limitato allo scopo.

Il 3 dicembre 2026 l'autorizzazione one-shot fornita dall'utente riguardava il solo task sintetico TAB-20261203-001 sul profilo principale, senza pubblicazione. Il tentativo si è fermato al preflight prima dell'avvio di Goose; lo stato riportato era claimed e goose_execution_status assente. Prima di ogni nuovo tentativo è richiesta ispezione read-only del claim. Quell'autorizzazione non si estende a task reali, invocazioni successive, polling esecutivo o pubblicazione.

L'early alpha resta one-shot e supervisionata: niente daemon che esegua task, niente retry/takeover automatico, niente accesso a dati personali/ADB/rish/Shevery, niente merge o push a main. Riferimento: [TAB automation gaps](archive/TAB_AUTOMATION_GAPS_AND_NEXT_STEPS_2026-12-07.md).



## D-026 — ChatGPT-led PR verification loop (11 dicembre 2026)

L'utente approva una divisione semplice delle responsabilità: ChatGPT è l'autorità di progettazione e sviluppo e scrive il codice; GitHub è la fonte di verità e il canale asincrono; TAB/Termux sono esecutori locali; Goose è un esecutore ausiliario opzionale e non decide requisiti o architettura.

Per il primo alpha, la Pull Request draft è l'unità di lavoro: ChatGPT crea/aggiorna branch e codice, aggiunge `tab:ready`; TAB interroga GitHub, valida repository/base/head SHA, prepara un worktree dedicato, esegue audit e profili fissi e pubblica report/label sulla stessa PR. Ogni nuovo head SHA genera una nuova verifica. Questo sostituisce come priorità il task JSON inbox + claim + Goose-centered execution del vecchio TAB V1; i componenti V1 restano legacy/riutilizzabili previa review, non sono dichiarati operativi.

Il PAT Termux iniziale è fine-grained e limitato al solo repository: Metadata read, Contents read, Pull requests read, Issues write per commenti/label; niente Contents write o Actions write. Token privato, mai passato a Goose o ai processi di test/build. Cookie di sessione esclusi. Un futuro upload di file generati localmente richiederà una capability Contents write separata e una nuova valutazione. Il PAT repository-scoped non è branch-scoped: il divieto di scrivere su `main` resta applicato dal worker e, dove possibile, da ruleset/branch protection.

Il polling si implementa per gradi: one-shot, foreground bounded, poi trigger Android verificato. Nessun merge, force-push, release o deployment automatico. I gate Goose invocation/execution restano chiusi; questa decisione non autorizza installazioni, task reali o operazioni su Termux.

Fonte operativa e criteri di accettazione: [TAB ChatGPT → GitHub → Termux execution loop](archive/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md).


## D-027 — Automazione GitHub–Termux come priorità assoluta (15 dicembre 2026)

La priorità immediata è completare il ciclo supervisionato GitHub → Termux → GitHub prima degli altri workstream. L'obiettivo iniziale è una prova end-to-end sintetica e ripetibile, seguita da un incarico reale strettamente circoscritto. L'affidabilità operativa viene subito dopo; l'hardening approfondito (supply chain, scansioni estese, difese ulteriori) viene dopo o in parallelo soltanto se non ritarda il percorso minimo.

Questo ordine **non rimuove i gate minimi**: input remoti non attendibili, operation ID e parametri tipizzati, policy locale esterna e non ampliabile dal task, verifica di schema/identità/SHA/integrità/scope, limiti e timeout, segreti esclusi dai processi figli, report redatti, publisher separato e autorizzazioni esplicite per modifiche al dispositivo. Polling reale, dispatch ed esecuzione remota restano disabilitati finché i relativi gate OS-isolation/egress non sono verificati e autorizzati.

Metodo: riusare i componenti TAB, trovare il blocco concreto successivo, applicare la modifica minima con test mirati e non fermare il lavoro Git-only per l'integrazione Goose. Goose è facoltativo e differito.

## D-028 — Execution bridge: eseguire il codice pubblicato, Goose differito (15 dicembre 2026)

L'utente chiarisce che il bridge GitHub–Termux non deve fermarsi alla lettura dei metadati o al solo audit read-only: il suo obiettivo è recuperare il codice dal commit GitHub esatto e far eseguire su Termux le operazioni autorizzate su quel codice, quindi restituire output, report e artefatti consentiti su GitHub. Il codice sottoposto a test/build deve corrispondere al contenuto effettivamente pubblicato al SHA approvato, senza riscritture implicite.

La richiesta remota non è un comando: la PR draft è l'unità di lavoro del primo alpha e identifica l'operazione tramite ID predefiniti e parametri tipizzati. Un dispatcher locale trusted risolve l'ID in entrypoint/profili versionati e approvati dalla policy locale. Non sono ammessi shell command, argv, script inline o percorsi arbitrari forniti da GitHub. La pubblicazione dei risultati è separata dall'esecuzione e deve essere idempotente, minimizzata e riferita allo SHA effettivamente eseguito.

**Goose non fa parte del percorso standard** e non è necessario per realizzare il bridge. Resta un'integrazione futura, separata e subordinata ai propri gate. Il bridge GitHub–Termux è distinto dall'Android companion/RunCommand bridge, che resta fixed-purpose.

Questa decisione definisce l'obiettivo architetturale, non dichiara che il ciclo sia già operativo e non autorizza da sola polling, dispatch, esecuzione su Termux, pubblicazione live o modifiche al dispositivo.


## D-029 — TAB approved smoke execution (17 dicembre 2026)

È approvato un solo comando manuale che, per una PR draft `tab:ready` selezionata esplicitamente, legge dal commit esatto esclusivamente `tests/bridge_smoke/smoke.py` e ne esegue i byte soltanto se il Git blob SHA coincide con `f42fc4630badf6df64906644c733737524ac0e88`; usa Python `-I -S`, cwd temporanea, ambiente minimo, nonce, timeout 5 s e output massimo 256 byte, poi pubblica un receipt redatto. La deroga riguarda solo quei byte approvati: `TAB_DEVTOOLS_EXECUTION_GATE_PASSED` e i gate Goose restano `False`; nessun polling, dispatch generale, shell arbitraria o esecuzione di altro codice è autorizzato.



### Addendum implementativo — receipt smoke e cleanup di `tab:ready` (18 dicembre 2026)

Il comando `bridge_smoke_cli` rimuove `tab:ready` soltanto dopo aver verificato la pubblicazione del receipt. Se il cleanup fallisce, il receipt resta valido e il risultato espone separatamente `label_removal.status = failed`; non viene riportato un falso fallimento della pubblicazione. Se l'etichetta è già assente, il risultato lo dichiara senza inviare una seconda mutazione. Se i riferimenti cambiano prima della DELETE, il receipt resta pubblicato e il cleanup viene segnalato separatamente senza mutare l'etichetta.

Se il cambio head viene rilevato dopo la DELETE, il comando rilegge la PR e tenta di riaggiungere `tab:ready` soltanto se conferma che è ancora la stessa PR draft aperta, sullo stesso repository e sulla stessa base, con il solo SHA head cambiato; in caso contrario non riaggiunge la label. La sequenza GET→POST non è atomica: una mutazione concorrente dopo la lettura di eleggibilità resta una race residua e il comportamento non è un lock distribuito né una garanzia exactly-once. La riconciliazione è condivisa anche dal publisher dei report: dopo un errore nella verifica post-DELETE viene riletta la PR e `tab:ready` viene riaggiunta soltanto per la stessa PR ancora open/draft, sullo stesso repository, base e head ref, con il solo SHA head cambiato. La pubblicazione delle receipt smoke e dei report viene confermata con un read-back esatto di marker e body; un POST ambiguo non viene ripetuto automaticamente.

Il comportamento è coperto da test sintetici, inclusi i casi di cambio base e PR chiusa; non implica esecuzione su Termux o attivazione di polling/dispatch.

## D-030 — Priorità al contenimento degli errori operativi (17 dicembre 2026)

La priorità primaria di sicurezza di Segretar IA è prevenire errori accidentali e limitarne le conseguenze: operazioni non volute, target o parametri errati, duplicazioni, stati parziali, perdita di dati, effetti collaterali e pubblicazioni involontarie. La resistenza a un attaccante determinato che abbia già ottenuto esecuzione con lo stesso UID non è il requisito primario; il rischio residuo deve essere dichiarato e non va descritto come matematicamente nullo.

I controlli prioritari sono policy locale e operation ID allowlisted, parametri tipizzati, preflight, dry-run, autorizzazioni graduate, conferma delle operazioni distruttive, backup/rollback, idempotenza, recovery, timeout, limiti di risorse, redazione e audit. Task, PR, commenti, label e contenuti esterni non concedono autorizzazioni.

La decisione non elimina le protezioni minime contro input remoti non attendibili, errori di supply chain o esposizione di credenziali. Non rende PRoot una sandbox OS e non autorizza shell remota, esecuzione arbitraria di codice PR, polling, dispatch generale, Goose o modifiche al dispositivo. I gate esistenti restano invariati fino a verifica e autorizzazione separate.

La direzione futura è separare il contratto delle operazioni dal trasporto GitHub, così che un task store locale, il dispatcher e la memoria operativa possano funzionare offline. GitHub potrà essere scollegato solo dopo prove di continuità, recovery e sincronizzazione senza perdita o duplicazione.


## D-031 — Contratto minimale del primo round-trip TAB (18 dicembre 2026)

Per il primo round-trip GitHub → Termux → GitHub, inizialmente read-only, **non si introduce un manifest JSON remoto versionato**. Il contratto iniziale resta fisso e minimale: la PR draft selezionata e i suoi metadati GitHub identificano il lavoro; repository, PR, base e head SHA vengono verificati; il worker locale usa esclusivamente operazioni e parametri definiti dal registry e dalla policy locali. Nessun testo libero, comando, script, argv o percorso remoto diventa un'istruzione eseguibile.

La decisione rinvia manifest, schema e versionamento a una fase successiva, quando l'introduzione di più operazioni o di un innesco remoto li renda necessari e il relativo contratto sia revisionato. Il primo round-trip non esegue codice della PR: i controlli trusted trattano il contenuto remoto come dati. Resta distinta l'eccezione D-029: comando manuale one-shot limitato ai soli byte SHA-pinned di `tests/bridge_smoke/smoke.py`, già approvati per la receipt fixed-purpose; non autorizza altri file o codice della PR.

Questa decisione approva soltanto la forma del contratto iniziale. Non approva automaticamente la specifica tecnica ridotta descritta in docs/TAB_EXECUTION_BRIDGE_SPEC.md, non definisce i permessi del publisher (D-032), non risolve il lifecycle di `tab:ready` e non autorizza polling, dispatch, test/build, pubblicazione live, modifiche a Termux o attivazione Goose. Resta subordinata alla coerenza con le decisioni e i documenti dipendenti, incluso il threat model e il relativo contenimento degli errori.

## D-032 — Separazione dei permessi read e publisher TAB (18 dicembre 2026)

Per il primo round-trip TAB si mantengono **due fine-grained Personal Access Token distinti**, entrambi limitati al solo repository `FrancescoCognome/termoose`, con scadenza esplicita e rinnovo manuale:

- **Read/fetch PAT:** `Metadata: read` (obbligatorio), `Contents: read` e `Pull requests: read`. Serve all'intake/verifica PR e al fetch del commit esatto. Non concede scritture.
- **Publisher PAT:** `Metadata: read` (obbligatorio), `Pull requests: read` e `Issues: write`. Serve a leggere e ricontrollare la PR, leggere i commenti, creare la receipt/report e rimuovere o riaggiungere esclusivamente la label operativa `tab:ready` nei flussi che lo prevedono.

La scelta di `Issues: write` per il publisher è intenzionale: gli endpoint condivisi per commenti e label su una pull request sono esposti dalle Issues REST API; la documentazione GitHub ammette per tali operazioni permessi Issues o Pull requests in scrittura. Si sceglie Issues per evitare di concedere il più ampio permesso Pull requests in scrittura, che abilita anche operazioni proprie delle PR (ad esempio aggiornamento branch e gestione review). Il publisher non riceve `Contents: write`, `Actions: write`, `Administration` o `Workflows`.

Il publisher è un componente separato: il read/fetch PAT non viene usato per scrivere; il publisher PAT non viene passato a Git fetch, auditor, test/build o altri processi figli. I processi che eseguono contenuto della PR non ereditano nessuno dei due token. Entrambi i token restano fuori da prompt, task, workspace, argv, log e report.

La verifica dei permessi effettivi non è sostituita dal controllo del formato del PAT. Prima di considerare provata la pubblicazione live, occorre una prova controllata su una PR sintetica: letture richieste, creazione di un singolo commento redatto e gestione della sola label prevista, con read-back e controllo dei permessi/risposte API. Un eventuale errore di autorizzazione deve bloccare il flusso; nessun retry cieco o ampliamento automatico dei permessi.

Questa decisione definisce il modello dei permessi, ma non autorizza provisioning dei token, operazioni sul dispositivo, polling, dispatch, test/build automatici, pubblicazione live, merge o attivazione Goose. Le prove Termux e i gate runtime restano separati.

**Limite della granularità del PAT.** `Issues: write` è un permesso a livello di risorsa/repository, non una ACL limitata ai soli endpoint commenti e label: il token può autorizzare anche altre operazioni Issues in scrittura. La riduzione ai soli metodi e percorsi necessari è quindi applicata dal publisher trusted tramite allowlist interna e test; non è una restrizione crittografica del PAT. Il rischio residuo è accettato per il primo alpha in quanto il token non ha `Contents: write` né `Pull requests: write`, resta separato dal read/fetch token e non viene ereditato dai processi che eseguono contenuto PR. Questa limitazione deve comparire nella documentazione operativa e nella revisione di sicurezza prima del provisioning live. L'allowlist applicativa è stata integrata in `main` tramite PR #181 (merge del 19 dicembre 2026). Questa integrazione non riduce il privilegio repository-wide del PAT né dimostra i permessi API effettivi del token; l'efficacia resta limitata al publisher trusted e ai relativi test, senza costituire un confine OS.


## D-033 — Mercury Agent come agente personale complementare a Goose (18 dicembre 2026)

L'utente decide di adottare [Mercury Agent](https://github.com/cosmicstack-labs/mercury-agent) come nuova componente dell'ecosistema Segretar IA, con un ruolo distinto e complementare a Goose. Il modello d'uso è quello di due agenti autonomi scelti in base al compito: Goose per il lavoro operativo/tecnico e Mercury per l'assistenza personale persistente, la memoria e i canali/automazioni che verranno autorizzati.

Mercury non sostituisce Goose, non è un plugin Goose e non è subordinato a Goose. Non viene introdotta una gerarchia, un coordinamento automatico o una condivisione implicita di memoria, credenziali, workspace e permessi. Segretar IA resta il progetto che ospita e documenta entrambi i componenti.

L'upstream dichiara supporto Android/Termux. Il package manifest letto il 18 dicembre 2026 riportava `@cosmicstack/mercury-agent` versione `1.5.5`, licenza MIT e Node.js `>=22.0.0` per l'installazione npm; la dipendenza opzionale `better-sqlite3` richiede una verifica specifica su Termux. La versione osservata non costituisce un pin approvato né prova di installazione.

L'adozione è **documentale e architetturale**: non autorizza installazione, avvio di daemon, configurazione di canali, accesso alla home, attivazione di scheduler/heartbeat/bots, installazione di plugin/MCP o uso di credenziali. Prima dell'uso servono verifica di release/provenienza, modalità d'installazione, dipendenze native, permessi, consumo risorse, backup e rimozione.

La modalità Ask Me deve restare attiva; Allow All e approvazioni persistenti generalizzate non sono ammesse nella configurazione iniziale. I permessi applicativi Mercury non sono una sandbox OS e non riducono i privilegi same-UID di Termux. I gate Goose e TAB restano indipendenti e invariati: Mercury non riceve task GitHub e non può invocare il dispatcher TAB.

La documentazione tecnica e i criteri di accettazione sono in [MERCURY_AGENT.md](MERCURY_AGENT.md); il registro machine-readable è in [deps/external-projects.yaml](../deps/external-projects.yaml).


## D-034 — HarnessMM come capacità di Agent Intelligence per Goose e Mercury (19 dicembre 2026)

L'utente approva la direzione di valutare e progettare HarnessMinusMinus (HarnessMM) per entrambi gli agenti Goose e Mercury. La documentazione viene collocata sotto Second Brain / Agent Intelligence, separata dalla Knowledge Base e dal RAG: HarnessMM opera sul flusso decisionale dell'harness e non gestisce la conoscenza canonica.

La fonte canonica selezionata per la valutazione e la futura integrazione è il repository mantenuto dall'autore [YuhuaJiang2002/HarnessMM](https://github.com/YuhuaJiang2002/HarnessMM), perché alla verifica del 19 dicembre 2026 risultava il più aggiornato. Il repository Microsoft [microsoft/HarnessMinusMinus](https://github.com/microsoft/HarnessMinusMinus) resta un riferimento distinto per confronto e provenienza. I pin sono registrati in `deps/external-projects.yaml` e devono essere ricontrollati prima dell'uso. La selezione non autorizza checkout, installazione o integrazione runtime.

La progettazione prevede adapter distinti per Goose e Mercury. I contratti di integrazione appartengono a Segretar IA e restano indipendenti dalle strutture interne HarnessMM. Context Provider, Knowledge Reference, Execution Context, Tool Catalog e Execution Receipt costituiscono i confini da stabilizzare prima dell'integrazione.

Il dispatcher, le capability policy e le approvazioni dell'agente host restano autoritativi. HarnessMM non esegue tool direttamente, non concede permessi, non introduce shell/argv/script remoti e non è collegato a TAB. Stato EDG, receipt, configurazioni e audit sono separati per agente e sessione; nessuna condivisione implicita di memoria, credenziali o workspace.

La sequenza approvata è: progettazione e prima stabilizzazione SB/KB; stabilizzazione dei contratti agentici; prototipo sintetico con dispatcher mock; adapter Mercury; adapter Goose; benchmark controllati. RSI resta disabilitato nella prima fase. La decisione non autorizza installazione, fork, modifica dei repository upstream, integrazione nei loop reali, esecuzione di callback o modifiche a Termux/Android.

Riferimenti: [Agent Intelligence](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md), [architettura HarnessMM](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md), [contratti](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md#11-contratti-di-integrazione-con-sbkb-e-host), [valutazione](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md#14-protocollo-di-valutazione-e-gate).


## D-035 — Segretar IA come identità del progetto (19 dicembre 2026)

L'utente ha scelto **Segretar IA** come nome del progetto e **Segretar** come forma breve. La motivazione è che l'ecosistema si è ampliato oltre il perimetro suggerito dal nome Termoose. L'identità deve rappresentare l'ecosistema personale complessivo, senza implicare una trasformazione in framework general-purpose o un obbligo di compatibilità universale.

**Aggiornamento operativo del 19 dicembre 2026:** l'utente ha chiesto di procedere autonomamente con le fasi preparatorie. Segretar IA è quindi adottato come identità visibile corrente nei documenti di ingresso, nelle fonti canoniche selezionate e nelle istruzioni dell'assistente. Termoose resta il nome precedente, conservato nei riferimenti storici e negli identificatori tecnici che non sono stati migrati.

La raccomandazione M1 è mantenere il repository principale e riorganizzarlo in-place, senza creare un terzo repository. La baseline selettiva dovrà essere costruita e verificata prima del cutover infrastrutturale. La decisione definitiva sullo slug GitHub resta aperta.

Per questa fase non vengono rinominati repository, branch, remote, package, API, variabili, percorsi, servizi o configurazioni; non si modificano licenze, Termux o Android. Il repository principale `FrancescoCognome/termoose` è temporaneamente pubblico per scelta esplicita dell'utente: non va cambiata la visibilità né considerata permanente senza una nuova istruzione. Il repository `termoose-public` mantiene ruolo e cronologia separati; non è un mirror e non riceve trasferimenti automatici.

La transizione resta graduale e tracciabile. È vietata la sostituzione globale indiscriminata. Nomi upstream, identificatori tecnici e riferimenti storici restano invariati quando servono a compatibilità o provenienza. Eventuali interventi locali richiedono verifica, rollback e autorizzazione esplicita.

Piano e inventario: [SEGRETAR_IA_MIGRATION_PLAN.md](SEGRETAR_IA_MIGRATION_PLAN.md), [archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md](archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md).

## D-036 — Notex come dipendenza locale gestita da Segretar IA (18 dicembre 2026)

L'utente approva `smallnest/notex` come dipendenza esterna indipendente di Segretar IA (precedentemente Termoose), allo stesso livello di TermSearch, Mindwtr, SiYuan, skills e MCP. Notex non è un modulo di TermSearch e non viene vendorizzato nel repository Segretar IA.

**Deployment:** Termux nativo, processo separato, loopback-only (`127.0.0.1`), dati persistenti in directory locale fuori da Git. Nessun Docker o PRoot nel percorso scelto. La porta resta non assegnata finché non viene verificata sul dispositivo e registrata in docs/PORTS.md.

**Modelli e provider:** Segretar IA possiede la selezione del modello, il routing, le credenziali e le policy. Notex deve usare un endpoint OpenAI-compatible del router Segretar IA. Non configurare chiavi provider autonome in Notex. Se l'API upstream non consente di separare chat, embedding e funzioni speciali, il pilot limita o disabilita le capacità non compatibili; nessun fallback cloud implicito.

**Vincoli upstream da risolvere:** Go version dichiarata in modo incoerente (go.mod 1.25.0, README 1.23+); replace locale non portabile `github.com/smallnest/langgraphgo => ../../`; API esterna autenticata con HashID senza token servizio dedicato; default bind `0.0.0.0`; retrieval attuale in `backend/vector.go` basato su slice in memoria e matching lessicale/carattere, senza prova di embedding/indice vettoriale persistente. La licenza del repository è Apache-2.0. Il commit upstream deve essere fissato solo dopo audit e build riproducibile.

**Implementazione incrementale:** (1) pin e build audit; (2) patch minima di auth single-user/token e bind; (3) configurazione provider Segretar IA; (4) prova funzionale chat/fonti e persistenza; (5) adapter HTTP Python e contratti/test; (6) tool MCP solo dopo stabilizzazione. Non abilitare OAuth di produzione, test mode, condivisione pubblica o provider esterni specifici come scorciatoie.

La decisione approva la direzione e la preparazione del pilot, non dichiara Notex installato, funzionante o equivalente a NotebookLM e non autorizza modifiche al dispositivo.


## D-037 — Controllo delle credenziali proporzionato al rischio (28 dicembre 2026)

Per acquisizioni e revisioni ordinarie di software FOSS pubblico senza account o integrazioni autenticate, il controllo predefinito deve concentrarsi su pattern di credenziali riconoscibili, assegnazioni sensibili e percorsi/configurazioni notoriamente riservati. Le euristiche generaliste ad alta entropia e il triage esteso sono riservati a una modalità approfondita esplicita o a casi con segnali concreti: API e servizi autenticati, credenziali operative, deployment privilegiati, dati privati o anomalie contestuali.

I finding non vengono soppressi automaticamente: sono classificati e prioritizzati, mantenendo visibili i casi non risolti. Un controllo ordinario superato non equivale a un audit forense completo. I file binari/opachi esclusi sono conteggiati e la copertura è dichiarata; il controllo ordinario non viene bloccato soltanto dalla presenza di normali asset binari, mentre la modalità approfondita resta fail-closed se non può esaminarli.

La modifica deve essere incrementale e retrocompatibile. In particolare, lo scanner completo usato dai controlli statici del consumer TAB mantiene le euristiche ad alta entropia e i test esistenti: la semplificazione del profilo ordinario non riduce i controlli applicati alle modifiche candidate per il bridge. Il supporto JSONC è un tema separato e non modifica la politica delle credenziali.


## Addendum — decisioni strategiche emerse dal grilling (31 dicembre 2026)

Le decisioni seguenti consolidano le risposte del proprietario nel confronto del 30–31 dicembre. Sono decisioni di direzione e requisiti; **non sono attestazioni di implementazione**. La specifica estesa, incluse le questioni aperte, è in [STRATEGIC_GRILLING_SYNTHESIS.md](STRATEGIC_GRILLING_SYNTHESIS.md).

| ID | Decisione | Stato |
|---|---|---|
| D-038 | Il Second Brain gestisce materiale utente e fonti esterne selezionate, costruisce conoscenza verificata e genera sintesi/ipotesi/conclusioni; la conoscenza consolidata resta revisionabile. Versioni, provenienza e dipendenze devono preservare la storia. | Direzione concordata; implementazione parziale/non verificata |
| D-039 | La qualità epistemica è trasversale: stato di verifica e provenienza accompagnano i risultati; le verifiche cercano controprove; conflitti non risolti restano espliciti, senza consenso artificiale. Nuove prove attivano riesame delle dipendenze. | Decisione concordata; pipeline completa non verificata |
| D-040 | Il coordinatore mantiene una rappresentazione globale di conoscenza, competenze, affidabilità, progetti, obiettivi, task, risorse e relazioni cross-domain; può proporre revisioni strutturali, da sperimentare in isolamento e sottoporre ad approvazione se importanti. | Direzione concordata; collocazione/runtime aperti |
| D-041 | Il router è uno dei pochi perni centralizzati del sistema decentralizzato-gerarchico e usa un decision model. Riferimento attuale dichiarato: d1-omni-600M primario, d1-3B fallback; prima il fallback, poi strategie ulteriori contestuali. | Decisione concordata; capacità e calibrazione da verificare |
| D-042 | summon è il meccanismo universale di delega per modelli locali/cloud e seconde opinioni. Router o agente possono selezionare il destinatario; il bypass della selezione non supera policy, autorizzazioni o limiti. Agenti possono delegare task secondari ricorsivi con risultati strutturati. | Direzione concordata; integrazione da verificare |
| D-043 | Council modulare e dinamico per dissensi, review, valutazione e critica; uso selettivo in base al valore atteso. Il router può terminare deliberazioni e sceglie sequenza/parallelo secondo fattibilità e beneficio. Lo storico confronta previsioni e risultati. | Direzione concordata; preset e runtime da validare |
| D-044 | L'iniziativa degli agenti è ammessa a scalare. Il router decide se e come estendere il lavoro entro mandato e policy. Le autorizzazioni restano gerarchiche; nessun agente può auto-concedersi privilegi o trasferire grant non posseduti. | Decisione concordata; policy applicative da specificare |
| D-045 | La protezione anti-allucinazioni è una pipeline a cascata trasversale a tutte le componenti, con controlli intermedi proporzionati al rischio, verifica su KB/fonti esterne e propagazione dello stato epistemico. I probe euristici non sostituiscono prove fattuali. | Decisione concordata; pipeline completa non verificata |
| D-046 | L'evoluzione usa esperimenti controllati e risultati d'uso quotidiano; suite di regressione, benchmark, criteri e risultati persistono e sono versionati. Ottimizzazioni reversibili possono essere automatizzate dopo regressioni; cambiamenti ampi/strutturali richiedono supervisione/approvazione. | Decisione concordata; automazione futura |
| D-047 | Disponibilità offline-first e capacità online-enhanced: task di rete accodati e ripresi, esperienza coerente, aggiornamento sincronizzato; risorse e parallelismo sono governati in modo adattivo e prudente. | Direzione concordata; comportamento runtime non verificato |
| D-048 | Agenda pratica e pianificazione ermetico-alchemica sono dimensioni autonome; i vincoli pratici non vengono subordinati automaticamente al simbolico. Gli impegni fissi non si spostano autonomamente. | Decisione concordata; implementazione da valutare |
| D-049 | Forecasting registra previsioni prima degli esiti, intervalli d'incertezza e affidabilità per dominio; parte da statistiche semplici e introduce variabili contestuali solo se migliorano le prestazioni. Timestral.cpp è candidato, non superiorità verificata. | Direzione concordata; modello/capacità da benchmarkare |
| D-050 | Il portafoglio di opportunità conserva idee non adottate e viene riesaminato sia con informazioni d'uso sia con aggiornamenti periodici su tecnologie, modelli e strumenti. Non ogni opportunità diventa task o priorità. | Decisione concordata |
| D-051 | Git versiona artefatti, decisioni, scenari ed esperimenti, ma non è stato scelto come database centrale. Architettura ibrida resta aperta. VIVATLAS è candidato possibile, non vincolo architetturale. | Decisione di non vincolare; scelta infrastrutturale aperta |
| D-052 | Il sistema deve valutare mezzi e fini, costo opportunità, sostenibilità, costi sommersi e discrepanze tra obiettivi dichiarati e scelte; può contestare priorità e proporre alternative, senza modificarle unilateralmente. | Direzione concordata; metriche e prassi da sviluppare |

