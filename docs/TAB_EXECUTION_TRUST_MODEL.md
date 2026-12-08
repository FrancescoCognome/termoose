# TAB — modello di fiducia e piano di esecuzione Goose

**Data:** 29 novembre 2026  
**Stato:** proposta architetturale per review; non autorizza invocazioni Goose, deployment o modifiche runtime.  
**Dipendenze:** D-021, D-022; PR #58 e #59 (prove namespace Android/Termux).

## 1. Decisione operativa immediata

TAB mantiene una separazione netta tra tre modalità, con gate diversi:

1. **Git-only non esecutiva (disponibile come obiettivo della V1 corrente):** intake, validazione, policy locale, claim supervisionato, workspace snapshot, controlli statici trusted, secret scan e publication preflight. Nessun codice del task viene eseguito e Goose non viene invocato.
2. **Goose locale supervisionato (uso manuale separato da TAB):** l'utente può continuare a usare Goose direttamente secondo la propria valutazione. Non è un'autorizzazione per TAB a invocarlo, né una modalità confinata. Fino a quando la provenienza/versione/configurazione del binario non è chiarita, evitare modifiche o aggiornamenti al binario e al profilo personale. Per eventuali prove future si richiede un profilo TAB separato e fixture non sensibili, ma ciò riduce la contaminazione e non crea una sandbox.
3. **Esecuzione automatica TAB → Goose (non abilitata):** task remoti o contenuti di repository possono influenzare il modello e i tool. Richiede un confine OS esterno al modello, testato e indipendente da prompt, cwd, branch Git e approval mode.

La modalità 2 non è un prerequisito per completare la modalità 1. La modalità 3 non deve bloccare il lavoro Git-only.

## 2. Evidenze e vincoli attuali

Le prove indipendenti eseguite nel contesto Termux il 29 novembre 2026 hanno dato EINVAL per `unshare --user` ed EPERM per `--mount`, `--pid --fork` e `--net`. Questo dimostra che le invocazioni testate non creano i namespace richiesti dal processo Termux corrente; non dimostra l'assenza generale di supporto nel kernel Android.

Conseguenza: non pianificare un sandbox `unshare` su questo contesto come se fosse disponibile. Non tentare workaround tramite root, escalation, modifiche kernel o installazioni non autorizzate. PRoot, directory dedicate, profilo Goose separato, allowlist di tool e prompt sono difese utili ma non equivalgono a un confine OS.

Restano inoltre aperti la provenienza/versione effettiva del binario Goose e la sua configurazione locale. Non leggere o trasferire segreti/sessioni personali per risolverli; qualsiasi ispezione futura deve essere minimizzata e read-only.

## 3. Threat model minimo

**Asset da proteggere**
- configurazioni e credenziali Goose/GitHub e token di provider;
- file privati e storage Android accessibili all'UID Termux;
- servizi Termoose locali e relative API;
- processi, porte, modelli e configurazioni runtime;
- integrità del repository, policy locale e stato TAB.

**Attori e input non attendibili**
- task e metadati Git remoti;
- codice, README, issue, documentazione, test e fixture del repository;
- output di tool e contenuti recuperati dal web;
- istruzioni indirette/prompt injection incorporate nei contenuti.

**Evento da contenere**
Un modello o un tool interpreta contenuto ostile e tenta di leggere/scrivere path esterni, eseguire processi, esfiltrare dati o raggiungere servizi non necessari al task.

**Obiettivo di sicurezza**
Un task repository-only non deve ottenere, per effetto del solo prompt o della decisione del modello, capacità ulteriori rispetto alla policy locale del singolo incarico. Il contenimento deve essere applicato fuori dal processo Goose e verificato con test negativi.

## 4. Matrice delle capacità

| Capacità | Git-only | Goose manuale supervisionato | Goose automatico TAB |
|---|---|---|---|
| Leggere task e repository | Sì, con parser/limiti | Sì, manualmente | Sì, workspace dedicata |
| Scrivere file | Solo metadata TAB e branch secondo policy | Secondo permessi utente | Solo workspace/task scope |
| Eseguire codice del repository | No | Solo scelta esplicita dell'utente | Solo dopo gate OS e policy |
| Shell/processi figli | No runner task | Disponibili secondo profilo manuale | Controllati e terminabili dal supervisor |
| Accesso a HOME/config personali | Nessun bisogno | Possibile per i permessi del processo | Negato dal confine OS |
| Rete | Git remoto strettamente necessario | Secondo ambiente manuale | Egress deny-by-default con allowlist |
| Servizi Termoose locali | Nessun accesso implicito | Solo uso manuale | Adapter dedicato per operazione e task |
| Dati personali/device/ADB/rish | No | Fuori dallo scope TAB | Negati per default; grant separato non previsto in v1 |
| Pubblicazione | Solo preflight oggi | Nessuna pubblicazione automatica | Branch/PR draft dopo controlli indipendenti |

## 5. Requisiti per l'executor automatico

Non imporre una tecnologia specifica. Accettare un meccanismo solo se dimostra tutti i requisiti seguenti:

1. **Filesystem:** vista filesystem dedicata; workspace scrivibile; nessuna lettura di HOME, profili Goose personali, credenziali, storage condiviso o dati non necessari. Protezione da symlink, hardlink, mount e path escape.
2. **Processi:** process tree/process group identificabile; timeout hard; terminazione affidabile di tutti i discendenti; nessun processo persistente oltre il task.
3. **Rete:** deny-by-default; allowlist esplicita per endpoint/protocollo; nessun accesso automatico a loopback/servizi Termoose o LAN. Git/provider necessari passano da broker o proxy con credenziali non esposte al modello.
4. **Risorse:** limiti imposti fuori dal modello per CPU, memoria, durata, output, spazio disco e numero di processi.
5. **Identità e segreti:** profilo TAB dedicato; nessun secret personale montato nella sandbox; credenziali effimere o brokerizzate per il solo push branch/PR.
6. **Integrità:** policy locale immutabile rispetto al task; workspace costruita da commit SHA verificato; output estratto come dati non eseguibili; ricontrollo diff/base/scope prima della pubblicazione.
7. **Verifica:** test avversariali che tentino lettura di HOME/config/segreti, path traversal, symlink escape, processi figli persistenti, connessioni non allowlist e accesso a loopback; ogni violazione deve essere negata e registrata senza contenere segreti.
8. **Operatività:** dry-run e fixture sintetiche; kill switch; stato incerto fail-closed; nessun retry/takeover automatico; audit di ogni grant e risultato.

Una semplice directory dedicata, PRoot, un container senza limiti di rete/filesystem verificati, un prompt, `cwd`, un branch Git o la modalità Goose `approve` non soddisfano da soli questi requisiti.

## 6. Architetture candidate e scelta

| Candidato | Vantaggi | Limiti / stato |
|---|---|---|
| A. Termux + namespace `unshare` | Mantiene tutto sul dispositivo | Non disponibile nelle prove effettuate; scartato per il contesto attuale |
| B. Termux + PRoot | Semplice da provare, filesystem virtualizzato | Non è un confine di sicurezza contro codice ostile con stesso UID; non accettato come executor remoto |
| C. Executor OS-isolated separato | Può offrire filesystem/processi/rete confinati | Richiede valutazione concreta; non deciso se locale Android o remoto |
| D. TAB Git-only + Goose manuale | Mantiene D-022, nessuna esecuzione remota non confinata | Non offre ancora automazione end-to-end |

**Percorso raccomandato:** D come stato immediato. In parallelo, studio tecnico non mutativo di C, dando priorità a un executor separato che non richieda di spostare i servizi Termoose. L'executor remoto è un fallback da sottoporre a decisione esplicita perché modifica il modello di collocazione operativa implicito in D-022; non va implementato né adottato per inferenza.

## 7. Roadmap incrementale e gate

### Fase 0 — consolidare il perimetro (adesso)
- [x] Registrare i risultati namespace Termux.
- [x] Separare modalità Git-only, uso manuale e invocazione automatica.
- [ ] Mantenere Goose adapter e polling esecutivo disabilitati.
- [ ] Conservare le PR stacked come draft; nessun merge automatico.

**Uscita:** documentazione coerente; nessuna modifica runtime.

### Fase 1 — completare TAB non esecutivo
- Completare review cumulativa delle tranche Git-only.
- Verificare che CLI, policy e comandi non possano invocare runner/Goose indirettamente.
- Rafforzare scanner segreti e controlli pubblicazione; secret scan euristico non è garanzia.
- Testare path/symlink, environment injection, hook/protocol Git, base SHA, scope, output e claim incerti.
- Mantenere pubblicazione branch/PR draft separata da merge e deployment.

**Gate:** tutti i controlli locali richiesti e CI sulla head esatta; nessuna esecuzione del codice task.

### Fase 2 — valutazione executor (solo progettazione)
- Confrontare opzioni Android app/processo isolato, ambiente Linux dedicato e runner remoto effimero.
- Per ciascuna opzione verificare concretamente filesystem, processi, rete, risorse, gestione segreti, costo/latency e integrazione Git.
- Mappare quali servizi locali Termoose non sarebbero raggiungibili dal runner; se indispensabili, definire adapter con API ristrette e autenticazione per task.
- Non installare, avviare o configurare alcun runner durante questa fase.

**Gate:** proposta con evidenze tecniche e threat model; decisione dell'utente prima di implementare o cambiare D-022.

### Fase 3 — prototipo confinato con fixture
- Solo dopo scelta esplicita della piattaforma e piano backup/rollback.
- Test sintetici offline prima; poi rete allowlist in ambiente di prova.
- Verificare tutti i requisiti della sezione 5, inclusi tentativi avversariali.
- Non usare repository/credenziali/dati personali reali nel primo prototipo.

**Gate:** review indipendente dei risultati; nessun task remoto reale.

### Fase 4 — Goose adapter e deployment supervisionato
- Chiarire provenienza/versione CLI e compatibilità senza aggiornare automaticamente il binario.
- Profilo TAB isolato dai dati personali; estensioni ridotte e allowlist.
- Adapter one-shot, timeout hard, process-tree cleanup, limiti output e kill switch.
- Dry-run, poi task sintetico autorizzato; infine task reale esplicitamente approvato.
- Ogni task mantiene branch/PR draft; merge e runtime restano separati.

**Gate:** autorizzazione esplicita per piattaforma, adapter, credenziali, rete e primo task.

## 8. Decisioni non prese

- Non è approvato l'uso di Goose non confinato in automatico, neppure con task considerati fidati.
- Non è approvato spostare Goose o i servizi Termoose su una VM.
- Non è approvato un executor remoto; resta un candidato subordinato a revisione di D-022.
- Non è approvato PRoot come sandbox.
- Non è approvato alcun accesso di Goose a dati personali, ADB/rish, storage Android o API mutative in v1.
- Non è autorizzata alcuna installazione, upgrade, escalation, modifica runtime o deployment.

## 9. Criteri di completamento del piano

Il piano è completato quando:
- le tre modalità e i relativi trust boundary sono documentati;
- TAB Git-only può essere sviluppato e verificato indipendentemente da Goose;
- la scelta dell'executor automatico è sostenuta da prove, non da supposizioni;
- la decisione di deployment e l'eventuale revisione D-022 sono esplicite;
- i gate e le autorizzazioni non possono essere ampliati da task remoti.

## Riferimenti

- `TAB_GOOSE_SECURITY_GATE.md`
- `GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md`
- `TAB_INTEGRATION_READINESS.md`
- `TAB_ANDROID_NAMESPACE_RESULTS_2026-11-29.md`
- `TERMOOSE_AGENT_BRIDGE_DESIGN.md`


## Aggiornamento review V1-O — pubblicazione fail-closed

La review cumulativa ha rilevato che il vecchio comando V1-C `git_cli publish` poteva effettuare push e creare una PR senza consumare l'evidenza V1-N. Il comando è stato disabilitato prima di ogni accesso al checkout/rete. V1-N resta un preflight non mutante; nessun publisher operativo è attivo. Questo chiude il percorso CLI più diretto di bypass, ma non equivale a una certificazione dell'intera catena né autorizza l'uso diretto delle primitive Python di trasporto.


## Aggiornamento — valutazione delle alternative executor (29 novembre 2026)

La valutazione preliminare delle opzioni è registrata in [TAB_EXECUTOR_OPTIONS_ASSESSMENT_2026-11-29.md](TAB_EXECUTOR_OPTIONS_ASSESSMENT_2026-11-29.md). L'addendum del 29 novembre raccomanda di studiare prima un utente Android secondario con Termux/Goose separati; un Work Profile gestito resta alternativa. Filesystem, loopback, rete, processi, VPN e accesso tra utenti devono essere verificati sul dispositivo. Un runner GitHub-hosted effimero resta un fallback per coding repository-only, senza segreti nel job non attendibile e senza accesso ai servizi locali. Nessuna opzione è approvata o installata; D-022 resta invariata.


## Addendum D-024 — executor nel profilo Android secondario (30 novembre 2026)

Questo addendum aggiorna la raccomandazione operativa precedente: l'utente ha scelto il percorso pragmatico dell'utente Android secondario dedicato `termoose` (ID 10), già creato e avviabile. Non si introduce FluxLinux, PRoot, Debian o un runner remoto. Il profilo principale conserva Kai, i servizi Termux esistenti, i modelli e i dati personali; il profilo 10 è destinato a Termux, Goose e TAB.

La decisione sostituisce il precedente blocco assoluto dell'adapter in attesa di una sandbox OS perfetta. **Non sostituisce il threat model con una falsa garanzia:** il confine è Android multi-user tra i due profili. All'interno del profilo 10, Goose conserva i permessi del proprio UID Termux e la rete disponibile; il cwd, il prompt, Git scope e timeout non lo confinano a livello OS. Questo rischio è accettato per il primo rollout soltanto se il profilo resta dedicato, privo di dati personali e credenziali estranee, senza Shevery/ADB/rish e senza condivisione storage con il profilo principale.

La nuova PR V1-AA aggiunge `goose_executor.py` e `execution.py`. L'esecuzione richiede `allow_goose_execution: true` e `expected_android_user_id: 10` nella LocalPolicy esterna al checkout; entrambi i grant sono locali e non modificabili dal task. La pubblicazione resta separata e richiede `allow_publication: true`. Il comando `execute` è one-shot, non un polling service; `--publish` richiede entrambi i grant. Nessun retry automatico, merge o deployment.

Prima di abilitare la policy restano necessari installazione autorizzata di Termux/Goose nel profilo 10, verifica CLI/versione, UID/HOME, assenza di canali laterali, test cross-user e prova sintetica sul dispositivo. Nessun runtime change o invocazione reale è avvenuto in questa PR. Il gate ora è un **gate di deployment e verifica del profilo**, non una ricerca indefinita di sandbox perfetta.

Dettagli e limiti: [TAB_GOOSE_SECONDARY_USER_EXECUTOR.md](TAB_GOOSE_SECONDARY_USER_EXECUTOR.md).


## Stato D-024 aggiornato — 1 dicembre 2026

Il bootstrap del Termux ufficiale nell'utente Android secondario ID 10 non è completabile sul dispositivo; vedere [TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md](TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md). D-024 è sospesa: il profilo 10 non è un executor TAB disponibile e non va usato per installare o invocare Goose. Non tentare copie del prefisso, symlink o fork non verificati.

D-022 resta invariata: Goose è il braccio operativo su Termux e l'esecutore materiale degli audit; i servizi già distribuiti non vengono ricollocati. La sospensione di D-024 non autorizza un executor alternativo né modifica il gate per l'invocazione automatica da task remoti. TAB resta Git-only/non esecutivo finché non viene verificato un percorso compatibile con D-022 e il supervisore non concede l'autorizzazione separata.


---

## Decisione V1-AD — Goose su Termux principale (2 dicembre 2026) [SUPERATO il 3 dicembre 2026]

Le sezioni precedenti che richiedono un confine OS esterno come prerequisito assoluto sono superate per l'early alpha. Termoose non è ancora usato nel quotidiano e si accetta che Goose operi con i permessi del processo Termux principale, senza container, VM, PRoot, profilo Android secondario o runner remoto.

Non si dichiara che questa modalità sia una sandbox: Goose può accedere a file, processi, configurazioni, credenziali e rete raggiungibili dallo stesso UID. Il prompt, cwd, branch Git e policy applicativa non impongono un confine OS. Il rischio residuo è documentato e potrà essere rivalutato se cambia la quantità o sensibilità dei dati e servizi disponibili al profilo principale.

La nuova implementazione V1-AD nella PR #93:
- abilita il percorso CLI one-shot soltanto tramite `allow_goose_execution: true` e `expected_android_user_id: 0` nella LocalPolicy locale;
- tratta task e repository come input non attendibili;
- mantiene workspace snapshot, timeout, limiti output/turni, process-group cleanup best-effort e controlli post-esecuzione;
- legge il solo token router `KAI_ROUTER_KEY` da `~/.config/kai-router/auth.env` senza eseguire il file;
- non avvia polling, scheduler o retry automatici;
- mantiene la pubblicazione separata con grant `allow_publication: true` e flag `--publish`;
- non esegue merge, auto-merge, push a `main` o deployment.

La PR è draft e non integrata. Nessuna policy locale, configurazione Goose o runtime Termux è stata modificata; nessun task remoto o invocazione Goose reale è stato eseguito.


---

## Correzione V1-AD — 3 dicembre 2026

La sezione del 2 dicembre intitolata "Decisione superseding — Goose su Termux principale" è superseduta nella parte in cui afferma che il rischio same-UID sarebbe già accettato o che l'utente avrebbe già autorizzato l'esecuzione automatica. La scelta del profilo principale come candidato operativo non equivale a una chiusura del gate né a un'autorizzazione one-shot.

La richiesta operativa corrente mantiene distinti:
- codice dell'adapter presente nella PR #93;
- gate di sicurezza, ancora aperto;
- kill switch statico `GOOSE_EXECUTION_GATE_PASSED = False`;
- autorizzazione one-shot del supervisore, non concessa;
- grant LocalPolicy, che resta necessario ma non sufficiente;
- eventuale deployment Termux, che richiede un'autorizzazione separata.

Il processo Goose sul profilo principale non è confinato a livello OS e può raggiungere le risorse dello stesso UID. Non viene dichiarato sandboxed. TAB non legge o inietta il token router condiviso. Nessun task remoto, subprocess Goose, accesso a credenziali o modifica runtime è stato eseguito.


## Stato live aggiornato — 7 dicembre 2026

La linea Goose corrente è la PR draft #122, head `074dba66064cbbd24b8de35ff73ec03eef226216`, basata su #117. La CI completa su questa head è in corso; l'ultima head verificata con CI push e pull_request entrambe verdi è `074dba66064cbbd24b8de35ff73ec03eef226216` (router 102/102, TAB worker 217/217). La PR resta stacked: #93 è diverged rispetto alla head aggiornata #91 (60 ahead / 12 behind), e il confronto con `main` è 863 ahead / 11 behind. Non retargettare direttamente #122 su `main` e non effettuare merge in blocco della catena senza riallineamento e review.

L'adapter mantiene distinti `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False`. Nessuna invocazione Goose, task remoto o modifica runtime è stata eseguita durante il consolidamento. Il test dispositivo sintetico della #120 non prova confinamento OS e non costituisce autorizzazione per ulteriori invocazioni.


**Aggiornamento CI finale — 7 dicembre 2026:** PR #122 head `074dba66064cbbd24b8de35ff73ec03eef226216`, base #117, compare 25 ahead / 0 behind. Push [#47718303497](https://github.com/FrancescoCognome/termoose/actions/runs/47718303497) e pull_request [#47718307628](https://github.com/FrancescoCognome/termoose/actions/runs/47718307628) success: validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217. Il confronto diretto con `main` resta 863 ahead / 11 behind (diverged); la catena non è pronta per merge autonomo.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.


---

## Stato live aggiornato — 7 dicembre 2026

La catena TAB Goose è stata riallineata con merge commit non-forzati: #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122. Le PR della catena restano open/draft/non-merged; nessuna è stata retargettata su `main`.

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) usa come base la head #117 `9c9c1f52ab4ad3c3cfee526d4836030233d6c983`. La head aggiornata #122 è `cf3f2bc794d471d50e09bd566fe666662abca14b`; compare base → head 44 ahead / 0 behind. CI sulla head esatta:
- push [#47785672926](https://github.com/FrancescoCognome/termoose/actions/runs/47785672926): success;
- pull_request [#47785682648](https://github.com/FrancescoCognome/termoose/actions/runs/47785682648): success.
- Repository validator: 227 file tracciati, 71 Python, 8 shell; router regression superata; TAB worker **222/222 test superati**.

L'integrazione conserva polling bounded foreground read-only (#91), recovery claim read-only (#106), profilo temporaneo e harness sintetico (#111/#114), gate d'invocazione (#115), diagnostica bounded e correzioni endpoint/CA-TLS (#117 e contenuti consolidati in #122). Il workaround keyring della #118 resta escluso perché inefficace sul dispositivo.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. I flag CLI e la LocalPolicy non possono aprirli. Nessuna invocazione Goose, metadata preflight, synthetic smoke, task remoto, deployment o modifica runtime Termux/Android è stata eseguita nel riallineamento. La CI verde non equivale a review o autorizzazione.


## D-025 — scelta operativa per l'early alpha (7 dicembre 2026)

La destinazione scelta è il Termux principale, con accettazione consapevole del rischio same-UID; non viene dichiarato un isolamento OS. Non si perseguono Nix-on-Droid, FluxLinux, VM, PRoot, profili Android alternativi o runner remoti. D-024 resta sospesa per il blocco del bootstrap Termux nel profilo 10.

La scelta non apre i gate: GOOSE_INVOCATION_GATE_PASSED = False e GOOSE_EXECUTION_GATE_PASSED = False restano chiusi. L'autorizzazione del 3 dicembre riguardava soltanto TAB-20261203-001; il preflight si è fermato prima dell'avvio Goose e il task è rimasto claimed senza receipt di esecuzione. Prima di ogni nuovo tentativo serve inspect-recovery in sola lettura. Nessuna autorizzazione a task reali, polling esecutivo o pubblicazione deriva da quella prova.


## Aggiornamento operativo — 7 dicembre 2026

La PR dedicata sopra #124 abilita `GOOSE_INVOCATION_GATE_PASSED = True` soltanto per i due probe metadata esatti e il synthetic smoke fisso su loopback, con flag one-shot obbligatori. `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso: l'esecuzione di task remoti continua a essere rifiutata prima dell'accesso Git e del subprocess.

L'apertura limitata non è una sandbox né una chiusura complessiva del gate. Nessun metadata probe, synthetic smoke, task remoto o deployment è stato eseguito; una nuova autorizzazione one-shot sarà richiesta prima della futura prova sul dispositivo.


## Aggiornamento live — launcher trusted, broker e Workspace MCP (7 dicembre 2026)

Le PR draft #127–#129 completano il wiring repository-side del provider trusted e del filesystem MCP. `RouterApplication.execute_tab_task()` è un metodo in-process non esposto via HTTP; controlla prima il gate e una LocalPolicy abilitata per Android user 0, quindi legge la credenziale dal callback già usato dal router per l'autenticazione. L'endpoint upstream deriva dal listener IPv4 loopback attivo e il modello è fissato a `kai-router`.

`execute_task_once` richiede esplicitamente credenziale, endpoint e modello trusted prima di intake/claim. `execute_goose` mantiene la credenziale upstream nel broker in-process; il provider custom temporaneo contiene soltanto endpoint, modello e nome della variabile `api_key_env`. Goose riceve `TAB_PROVIDER_SESSION_TOKEN`, non la credenziale upstream. Il processo MCP STDIO viene avviato con percorsi assoluti e `available_tools` limitati a `list_directory`, `read_file`, `write_file`, `create_directory`, `delete_file`; le scope sono derivate da LocalPolicy e dal task. La chiave sessione può essere ereditata dal processo MCP e resta accessibile ai processi same-UID: non è un confine OS.

Stato dei gate: `GOOSE_INVOCATION_GATE_PASSED = True` soltanto per metadata probes e synthetic smoke fisso su loopback, con autorizzazione one-shot; `GOOSE_EXECUTION_GATE_PASSED = False`. Il synthetic smoke storico è documentato separatamente. Le nuove integrazioni broker/MCP sono state validate soltanto con test mock CI: PR #129 head `4db0a3e463e2e62b43f87202d7df06e352425718`, push #1301 e pull_request #1302 success, router 113/113 e TAB 252/252. Nessuna prova provider-backed live, task reale, claim, publish o modifica runtime è stata eseguita.

Una prova provider-backed sintetica sul dispositivo richiede nuova autorizzazione one-shot esplicita; non autorizza né apre l'esecuzione di task reali. Nessuna PR è stata mergeata e `main` resta invariato.


## Smoke provider-backed one-shot — 7 dicembre 2026

È stata autorizzata una sola prova sintetica provider-backed. Il comando dedicato costruisce una RouterApplication temporanea su `127.0.0.1` e porta effimera con cloud disabilitato, ottiene la credenziale attraverso il callback trusted dopo il gate d'invocazione, e la passa al broker in memoria. Goose riceve solo `TAB_PROVIDER_SESSION_TOKEN`. Un singolo prompt fisso usa un turno, timeout 180 secondi e output massimo 64 KiB. La directory di lavoro è temporanea e vuota sotto HOME; tutte le estensioni Goose e gli strumenti sono disabilitati. Nessun task remoto o repository workspace viene letto o modificato.

Questa prova non usa il router service esistente né lo modifica: avvia un'istanza applicativa temporanea della stessa implementazione mantenuta, con backend locale chat/classifier preconfigurati e cloud disabilitato. Non è un test del backend se il servizio locale non è disponibile. Nessun retry automatico. Il task execution gate resta False.


**Precisazione per lo smoke provider-backed #130:** il profilo Goose temporaneo disabilita tutte le estensioni e non espone strumenti; non avvia il server MCP workspace. Il MCP resta parte dell'integrazione task #129, ma non è coinvolto in questa prova di sola connettività provider. Il workspace di lavoro è una directory temporanea vuota sotto HOME.
