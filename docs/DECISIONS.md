# Registro decisioni

**Baseline aggiornata:** 27 novembre 2026. La base storica runtime resta riferita al 22 novembre. Le decisioni più recenti prevalgono sulle note storiche, ma i conflitti vanno esplicitati.

## Decisioni architetturali

| ID | Decisione | Stato |
|---|---|---|
| D-001 | Goose è l'agente operativo su Termux; i modelli decidono e Goose esegue | Consolidata |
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
| D-015 | TermSearch è un sottoprogetto di Termoose, distinto dal router operativo Goose | Consolidata |
| D-016 | TermSearch usa modalità hybrid e priorità Balanced iniziale, con Quick/Balanced/Deep | Consolidata |
| D-017 | TermSearch: d1-600M primario, d1-3B fallback; AILO italiano, Obsessive ricerca fattuale inglese, Qwen estrazione/sintesi | Decisione architetturale; implementazione parziale |
| D-018 | Repository Termoose come fonte del codice proprietario e monorepo modulare (dettagli nella sezione D-018) | Consolidata, 26-11-2026 |
| D-019 | Rizzo-PII: microservizio Python separato; implementazione differita (dettagli nella sezione D-019) | Decisione tecnica utente; servizio standalone testato storicamente, router non integrato |
| D-020 | Goose: renderer Markdown nativo in tempo reale, estetica ibrida (dettagli nella sezione D-020) | Design approvato dall'utente; non implementato |
| D-021 | Termoose Agent Bridge: coordinamento Git-native ChatGPT ↔ Goose, autonomia supervised e pubblicazione via PR | Approvata per progettazione V1-A; worker non implementato |
| D-022 | Goose resta l'esecutore locale su Termux, anche per gli audit; servizi esistenti non vengono ricollocati, accesso per capacità e task | Approvata come direzione architetturale; gate di sicurezza TAB ancora aperto |
| D-024 | Percorso TAB/Goose nel profilo Android secondario (user 10), con grant locale separato; nessuna pretesa di sandbox interna a Termux | **Sospesa:** bootstrap ufficiale Termux non completabile nel profilo 10; nessun deployment o invocazione autorizzati |
| D-025 | Termux principale come executor early-alpha TAB, con rischio same-UID accettato e gate distinti | Approvata come destinazione operativa; non autorizza invocazioni o task reali |

## TermSearch come sottoprogetto

TermSearch appartiene a Termoose, con repository e ciclo di sviluppo propri. La sua responsabilità è ricerca web ibrida, aggregazione con provenienza e sintesi. Non sostituisce il router agentico Goose. Architettura fissata: hybrid, Balanced iniziale; repository https://github.com/DioNanos/termsearch. d1-omni-600M è il decisore primario e d1-3B il fallback. AILO-152M-v2-ITA prepara query italiane/Quick; Obsessive-1.7B è il ricercatore fattuale in inglese; Qwen3.5-0.8B estrae e sintetizza evidenze. Quick passa a Balanced se la revisione finale d1 è insufficiente; Balanced passa a Deep dopo il secondo round insufficiente; Deep non ha limite fisso e prosegue oltre tre tentativi se d1 lo ritiene utile. Le soglie d1 e i budget round/query restano parametri da validare.

## D-019 — Rizzo-PII: scelta tecnica, priorità e stato

Nella conversazione del 15–16 novembre l'utente ha scelto esplicitamente **l'opzione A: microservizio Python separato** per Rizzo-PII 0.3B, rimandandone l'implementazione a una fase successiva. La scelta è motivata dal fatto che Rizzo-PII è token classification, non un modello generativo GGUF per llama.cpp. L'opzione B basata su privacy-filter.cpp non è la direzione approvata.

Il 20 novembre la priorità è stata abbassata perché Groq risultava coperto da ZDR. La documentazione più recente ha poi rimesso al centro l'audit del percorso dati prima di implementare il filtro.

**Stato al 27 novembre:** decisione tecnica consolidata; il microservizio standalone ha test storici superati, ma il pacchetto d'integrazione non è stato installato e il router non ha una pipeline PII integrata. La cattura router del 26-11 mostra un adapter indipendente non importato dal router. Il test standalone non equivale a protezione egress.

ZDR non equivale ad anonimizzazione, non copre automaticamente provider diversi da Groq e non protegge i log locali. Prima dell'implementazione occorre completare l'audit di egress, provider, tool call e log. Dettagli ed evidenze: [PII_PIPELINE_AUDIT_2026-11-27.md](PII_PIPELINE_AUDIT_2026-11-27.md).

## D-018 — Repository proprietario e monorepo modulare

Il repository `FrancescoCognome/termoose` contiene il codice sviluppato direttamente per Termoose, i contratti, gli adapter, le configurazioni non segrete, i test e le procedure di deployment. Goose, TermSearch e gli altri progetti esterni mantengono repository e cicli di rilascio propri; Termoose li integra tramite adapter, senza vendorizzarli per default.

Si adotta un monorepo modulare: applicazioni in `apps/`, contratti in `packages/contracts/`, librerie condivise solo quando esiste riuso effettivo, adapter in `integrations/`, deployment in `deploy/` e test in `tests/`. Python e Node.js mantengono toolchain separate; i contratti tra runtime sono language-neutral. Termux è un target di deployment, non la fonte esclusiva del codice.

La decisione non autorizza la promozione automatica degli snapshot archiviati. Router e agenda saranno migrati solo dopo confronto con le sorgenti live, revisione, test e rollback. La struttura dettagliata è in `docs/REPOSITORY_STRUCTURE.md`.

## D-020 — Renderer Markdown Goose su Termux

Nella conversazione del 25 novembre l'utente ha scelto rendering in tempo reale e un'estetica ibrida, chiedendo di non mostrare i marcatori Markdown grezzi nel terminale. Figlet/Gangshit restano banner opzionali, non il motore di rendering. Il design è in `docs/GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md`. La decisione non autorizza modifiche al binario attuale: prima servono sorgenti Goose 1.6.0, toolchain verificata, test streaming e rollback.

## Punti non congelati

Ruoli definitivi di Spark-X, Bonsai e LFM2.5; attivazione d1-3B; stack RAG/wiki/File Search; integrazione Kai ↔ router; Mirage; schema chat fork/Council; benchmark linguistici; soglie e budget router.

## Regola

Ogni nuova decisione riporta data, motivazione, alternative, conseguenze, stato e documenti da aggiornare.

## D-021 — Termoose Agent Bridge (TAB)

Il 28 novembre 2026 l'utente ha approvato la progettazione di TAB con **autonomia supervised** e **pubblicazione tramite Pull Request**. Il repository Termoose funge da coda persistente e registro di task, stati e report tra ChatGPT e Goose su Termux. Goose e TermSearch mantengono repository e lifecycle separati.

La V1 è suddivisa in tranche: specifica/contratti; worker locale offline; Git adapter; adapter Goose; eventuale deployment rehearsal. Il worker non può modificare la propria policy, fare merge o push su `main`, né effettuare modifiche runtime. Ogni task è input non attendibile e non costituisce un'autorizzazione. Claim ambigui, errori e stati incoerenti sono fail-closed; nessun takeover automatico di claim orfani.

La prima tranche V1-A contiene design, protocollo, schema JSON e policy. Non introduce codice eseguibile, non installa servizi e non modifica Termux o Goose. Le fasi successive richiedono PR, test, revisione e autorizzazione distinta per qualunque attività sul dispositivo. Riferimento: [design TAB](TERMOOSE_AGENT_BRIDGE_DESIGN.md) e [protocollo](../coordination/PROTOCOL.md).


## D-022 — Goose come esecutore locale su Termux

Il 28 novembre 2026 l'utente ha confermato che Goose deve restare il braccio esecutivo locale di Termoose su Termux e svolgere materialmente il lavoro delegato e gli audit. Non si trasferisce l'intero agente su un host esterno e non si ricollocano i servizi Termux già distribuiti per introdurre TAB.

L'accesso di Goose viene progettato per capacità e per singolo incarico: repository in branch dedicato; audit runtime inizialmente read-only; accesso ai servizi tramite adapter/API locali allowlist; operazioni mutative, dispositivo, rish/ADB e dati personali richiedono scope e autorizzazioni distinte. Gli audit producono evidenze minimizzate e non applicano automaticamente remediation.

Questa decisione definisce il ruolo e la collocazione di Goose, ma non autorizza accesso illimitato né esecuzione automatica non confinata di task remoti. Il gate di sicurezza Goose resta obbligatorio: versione/configurazione da verificare, profilo TAB separato, confine OS dimostrato oppure TAB Git-only, dry-run e test avversariali. L'accettazione del rischio non confinato richiede una decisione informata separata. Nessun deployment o cambiamento runtime è autorizzato.

Riferimento: [architettura Goose esecutore Termux](GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md).


## D-023 — Modello di fiducia e modalità di esecuzione TAB (29 novembre 2026)

**Stato:** proposta architetturale documentata in PR draft; non sostituisce né modifica D-022.

Si distinguono tre modalità con gate separati: (1) TAB Git-only non esecutivo, che non invoca Goose né esegue codice dei task; (2) Goose usato manualmente dall'utente su Termux, che resta fuori dall'automazione TAB e non è considerato confinato; (3) invocazione automatica Goose da TAB, non abilitata finché non è dimostrato un confine OS su filesystem, processi, rete e risorse.

Le prove indipendenti del 29 novembre mostrano che il contesto Termux testato non crea i namespace richiesti da `unshare`; non si deduce l'assenza generale di supporto nel kernel. La strategia `unshare` è quindi esclusa per il contesto attuale. PRoot e profili separati sono mitigazioni, non sandbox.

**Percorso proposto:** completare TAB Git-only e valutare in parallelo executor confinati alternativi senza spostare i servizi Termoose. Un executor remoto resta un'opzione subordinata a decisione esplicita e possibile revisione di D-022. Nessuna installazione, deployment, invocazione Goose, modifica runtime o accettazione del rischio non confinato è autorizzata.

Riferimento: [modello di fiducia e piano TAB](TAB_EXECUTION_TRUST_MODEL.md).


## D-024 — Goose automatico nel profilo Android secondario dedicato

Il 30 novembre 2026 l'utente ha approvato l'approccio pragmatico: usare l'utente Android secondario `termoose` (ID 10) come confine esterno per TAB/Goose, senza aggiungere FluxLinux, PRoot, Debian o altri livelli. Il profilo principale conserva Kai, i servizi Termux esistenti, i modelli e i dati personali. Il profilo 10 è destinato soltanto a Termux, Goose e TAB.

Questa scelta **non dichiara una sandbox per task**: Goose e le sue estensioni mantengono i permessi del processo Termux nel profilo 10, possono accedere ai file disponibili a quell'UID e dispongono della rete del profilo. Prompt, cwd, scope Git e timeout non sono confini OS. Il rischio residuo è limitato mantenendo il profilo 10 dedicato e senza dati personali o credenziali estranee ai task.

La policy locale indipendente mantiene `allow_goose_execution=false` per default e richiede `expected_android_user_id=10`; la pubblicazione necessita del grant distinto `allow_publication=true`. Nessun task remoto può modificare tali valori. Il primo rollout è one-shot: niente polling, retry automatici, takeover, merge o deployment.

La PR V1-AA implementa l'adapter e i test sintetici, ma non installa Termux/Goose nel profilo 10 e non li invoca. Prima dell'attivazione servono installazione/configurazione autorizzata, verifica UID/HOME, assenza di canali ADB/rish/Shevery, test di isolamento cross-user e un task sintetico sul dispositivo. Nessuna modifica runtime è autorizzata da questa decisione.

Dettagli operativi: [TAB_GOOSE_SECONDARY_USER_EXECUTOR.md](TAB_GOOSE_SECONDARY_USER_EXECUTOR.md).


### Aggiornamento D-024 — 1 dicembre 2026

Il bootstrap ufficiale Termux nel profilo Android secondario ID 10 non è completabile; il percorso è documentato in [TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md](TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md). D-024 è quindi sospesa e non costituisce un target di deployment valido. Non tentare workaround con copia del prefisso, symlink o fork non verificati.

Questa sospensione non modifica D-022: Goose resta l'agente operativo locale su Termux e l'esecutore materiale degli audit; i servizi già distribuiti non vengono ricollocati. L'automazione TAB → Goose resta un gate separato: nessuna invocazione da task remoti finché non esistono un percorso di esecuzione verificato e un'autorizzazione esplicita distinta.


## D-025 — Termux principale come executor early-alpha TAB (7 dicembre 2026)

L'utente conferma come destinazione pratica per l'early alpha il **Termux principale già in uso**, accettando consapevolmente il rischio residuo same-UID. Sono escluse per questa linea Nix-on-Droid, FluxLinux, VM, PRoot, profili Android alternativi e runner remoti. D-024 resta sospesa: il bootstrap ufficiale Termux nel profilo Android secondario ID 10 non è completabile nel contesto documentato.

Questa decisione descrive la collocazione operativa e l'accettazione del rischio; **non dichiara Goose sandboxed** e non apre i gate del repository. GOOSE_INVOCATION_GATE_PASSED = False e GOOSE_EXECUTION_GATE_PASSED = False restano distinti e chiusi. La LocalPolicy mantiene allow_goose_execution=false e allow_publication=false per default; l'eventuale grant deve essere locale, esterno al checkout e limitato allo scopo.

Il 3 dicembre 2026 l'autorizzazione one-shot fornita dall'utente riguardava il solo task sintetico TAB-20261203-001 sul profilo principale, senza pubblicazione. Il tentativo si è fermato al preflight prima dell'avvio di Goose; lo stato riportato era claimed e goose_execution_status assente. Prima di ogni nuovo tentativo è richiesta ispezione read-only del claim. Quell'autorizzazione non si estende a task reali, invocazioni successive, polling esecutivo o pubblicazione.

L'early alpha resta one-shot e supervisionata: niente daemon che esegua task, niente retry/takeover automatico, niente accesso a dati personali/ADB/rish/Shevery, niente merge o push a main. Riferimento: [TAB automation gaps](TAB_AUTOMATION_GAPS_AND_NEXT_STEPS_2026-12-07.md).


### Aggiornamento D-025 — 7 dicembre 2026

È autorizzata la modifica repository-side che apre il gate d'invocazione soltanto per metadata preflight e synthetic smoke fisso su loopback, con autorizzazioni CLI one-shot. Il gate di esecuzione task resta `GOOSE_EXECUTION_GATE_PASSED = False`; questa modifica non autorizza task remoti, invocazioni sul dispositivo, pubblicazione o deployment. Il rischio same-UID resta accettato soltanto nel perimetro del test sintetico controllato, senza dichiarare sandbox. Prima di eseguire la prova su Termux servirà una nuova autorizzazione one-shot riferita al comando specifico.


## D-026 — TAB come prerequisito prioritario dello sviluppo accelerato (8 dicembre 2026)

L'utente stabilisce che l'automazione TAB → Goose, fino a renderla operativa entro i gate di sicurezza approvati, è la priorità immediata e la condizione necessaria per accelerare il successivo sviluppo di Termoose. Gli altri workstream della roadmap (router hardening non strettamente necessario a TAB, PII/cloud, Agenda/Mindwtr, TermSearch, inventario modelli, Liara, RAG/memoria, Council e specialisti) sono subordinati e non devono essere sviluppati in parallelo prima del raggiungimento del traguardo TAB.

La priorità non annulla i requisiti di sicurezza, privacy, revisione, test, autorizzazioni o rollback; non consente di saltare gate né di abilitare task reali automaticamente. Le attività strettamente necessarie a rendere TAB sicuro e verificabile restano nel percorso prioritario.

Il precedente provider-backed smoke ha terminato con exit code 1; la causa non è determinata. L'eventuale spegnimento notturno del telefono per batteria esaurita è un'ipotesi plausibile, non una causa verificata. Non effettuare retry, invocazioni Goose, task o modifiche runtime senza la relativa autorizzazione esplicita.

**Criterio di uscita del focus TAB:** percorso sintetico provider-backed ripetibile e riuscito su Termux; ciclo TAB end-to-end verificato con task sintetici; gate di sicurezza e autorizzazioni esplicitamente superati; report e pubblicazione supervisionata validati senza merge o deploy impliciti. Solo dopo tale uscita si riprendono gli altri workstream, secondo la roadmap aggiornata.
