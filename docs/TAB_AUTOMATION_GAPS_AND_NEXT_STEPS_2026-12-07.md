# TAB — analisi delle lacune per l'automazione

**Data:** 7 dicembre 2026  
**Stato:** piano operativo e codice Git-only portati nella PR draft #124; non mergeati, non distribuiti su Termux e non eseguiti sul dispositivo.

## Sintesi

Il percorso più rapido è completare prima l'automazione Git-only già implementata e preparare l'executor Goose sul Termux principale, mantenendo i gate chiusi fino alla verifica sintetica sul dispositivo. Non serve importare l'intera storia Git delle PR #60–#73: i moduli, i test e la documentazione necessari sono stati portati selettivamente dalla linea aggiornata #122 nella catena corrente #46 → #123 → #124.

## Funzioni ora presenti nel codice candidato

- **Intake e policy:** fetch bounded dell'inbox, validazione schema/digest, policy locale esterna al checkout e pianificazione senza claim.
- **Lifecycle:** prepare/claim legato al commit inbox, workspace privata, manifest, check statici trusted e report.
- **Pipeline one-shot:** orchestrator_cli run TASK_ID collega intake, policy, prepare/claim, controlli statici e publication preflight. Non esegue il codice del task.
- **Publisher separato:** orchestrator_cli publish TASK_ID crea un singolo snapshot commit e una sola PR draft verificata. Richiede allow_publication=true nella policy locale; il default è false. Non fa merge né push a main.
- **Polling:** poll-once è read-only per default; la preparazione richiede la selezione esplicita di un solo task ID. poll-bounded è un loop foreground read-only, opt-in, massimo 10 cicli e budget massimo 600 secondi; non reclama, prepara o esegue task e non crea un servizio persistente.
- **Recovery:** inspect-recovery TASK_ID legge lo stato locale e il claim remoto senza mutarli. Non effettua retry, cleanup o takeover.
- **Executor Goose:** il percorso one-shot è presente come prototipo, ma GOOSE_INVOCATION_GATE_PASSED = False e GOOSE_EXECUTION_GATE_PASSED = False. CLI e policy non possono aprire questi interruttori.

## Cosa manca per l'automazione effettiva

1. **Verifica e distribuzione della catena Git-only:** review cumulativa e CI della nuova PR #124; nessun merge è implicito.
2. **Recovery del precedente task sintetico:** TAB-20261203-001 risulta ancora claimed, con goose_execution_status assente. Il tentativo autorizzato il 3 dicembre si è fermato al preflight prima dell'avvio di Goose. Prima di un nuovo tentativo va eseguita soltanto l'ispezione read-only del claim; non creare un claim duplicato e non tentare takeover.
3. **Preflight dispositivo:** diagnosticare il blocco del preflight Goose nel Termux principale senza leggere o copiare configurazioni personali o segreti. La precedente autorizzazione era limitata al task sintetico e non è un'autorizzazione permanente.
4. **Prova sintetica aggiornata:** dopo il preflight e una nuova autorizzazione one-shot, verificare la richiesta loopback sintetica. La prova non deve leggere l'inbox di task reali né usare provider/credenziali personali.
5. **Apertura separata dei gate:** soltanto dopo esito osservato e review si potrà valutare una modifica revisionata dei gate d'invocazione/esecuzione. La policy locale deve restare indipendente e limitata al profilo Android principale (expected_android_user_id: 0).
6. **Primo task reale:** richiederà autorizzazione esplicita per quel task, scope minimo, policy locale, controlli post-esecuzione e pubblicazione disabilitata. Il polling bounded attuale non esegue task: non va trasformato implicitamente in un daemon esecutivo.

## Decisione sull'executor

Per l'early alpha il target operativo è il **Termux principale già in uso**. Il rischio residuo same-UID è accettato consapevolmente come compromesso operativo, ma non viene descritto come sandbox o isolamento OS. Non si riaprono le alternative già escluse: Nix-on-Droid, FluxLinux, VM, PRoot, profili Android alternativi o runner remoti.

Il profilo secondario ID 10 resta escluso: il bootstrap ufficiale Termux non è completabile nel contesto documentato. Le prove unshare del 29 novembre non hanno consentito di creare i namespace richiesti nel Termux verificato.

## Limiti che restano obbligatori

- Task remoti e contenuti del repository sono input non attendibili, mai autorizzazioni.
- Nessun segreto personale in prompt, report, commit o PR.
- Policy locale fuori dal checkout; scope task non può ampliarla.
- Nessun retry o takeover automatico per claim incerti/orfani.
- Pubblicazione solo su branch dedicato e PR draft; nessun merge, push a main o deployment.
- Modifiche runtime Termux/Android, invocazioni Goose e task reali richiedono un passaggio separato e autorizzazione esplicita.

## Prossimo intervento richiesto all'utente

Dopo review e CI della #124 servirà un solo passaggio sul dispositivo: ispezionare in sola lettura il claim del task sintetico rimasto aperto e condividere l'esito minimizzato. Solo dopo si potrà preparare una nuova prova sintetica one-shot. Nessuna attività sul dispositivo viene eseguita da questa PR.


### CI finale della PR #124 — 7 dicembre 2026

La head `6c8bab2b2d50ed5a4b2ed70187e28b40e1ffb0a1` ha completato la workflow push [#1250](https://github.com/FrancescoCognome/termoose/actions/runs/47812314260) con esito success: repository validator 233 file tracciati (74 Python, 8 shell), router regression 110/110 e TAB worker 225/225. La workflow pull_request non ha prodotto una run separata su questa base; la validazione completa sulla head è stata eseguita dall'evento push. La PR resta draft e non merged.


**Stato del claim:** prima di riprovare TAB-20261203-001 eseguire inspect-recovery in sola lettura; non reclamare di nuovo e non fare takeover automatico.


## Addendum prioritario — automazione come priorità assoluta (15 dicembre 2026)

Questa decisione utente aggiorna l'ordine del lavoro e prevale sulle precedenti formulazioni che potevano far apparire l'hardening completo come prerequisito generale per iniziare l'automazione.

**Priorità assoluta:** completare il ciclo GitHub → Termux → GitHub con il percorso minimo supervisionato e ripetibile. L'assistente prepara task/codice su un branch GitHub; il worker locale valida e svolge l'operazione autorizzata; report/receipt minimizzato torna su GitHub; l'assistente legge l'esito e continua. Primo criterio di accettazione: prova sintetica end-to-end verificata; poi incarico reale circoscritto con autorizzazione specifica.

**Hardening approfondito: seconda priorità.** Isolamento OS/egress, supply chain e difese ulteriori devono essere sviluppati dopo o in parallelo soltanto se non ritardano il percorso minimo. Non attendere una sandbox perfetta per costruire il trasporto, il dispatcher e le operazioni locali ristrette. Non dichiarare però il rischio same-UID come isolamento.

**Minimo obbligatorio da subito:** task non attendibili; operation ID fissi e parametri tipizzati; policy locale esterna e non modificabile dal task; pin/schema/integrità/scope verificati; limiti e timeout; nessuna shell remota arbitraria; nessuna credenziale nei payload/report/log; workspace e branch dedicati; pubblicazione separata e supervisionata; autorizzazione esplicita per modifiche Termux/Android. I gate Goose invocation/execution e publication restano distinti e non si aprono automaticamente con questa decisione.

**Metodo:** riusare i componenti TAB già presenti; individuare il singolo blocco che impedisce il ciclo completo; implementare la correzione minima con test e prova sul dispositivo quando autorizzata. Se Goose è bloccato, continuare sulle parti Git-only e sulle operazioni deterministiche che non lo richiedono. Evitare audit o perfezionamenti non bloccanti prima del primo ciclo.

Il system prompt canonico è in [CHATGPT_SYSTEM_PROMPT.md](CHATGPT_SYSTEM_PROMPT.md); la versione compatta per le istruzioni ChatGPT è in [CHATGPT_PROJECT_INSTRUCTIONS.md](CHATGPT_PROJECT_INSTRUCTIONS.md).
