# TAB — revisione del gate per l'esecuzione di task reali

**Data:** 7 dicembre 2026  
**Base della revisione:** PR #125, head `fb710e5fd4bf7abc84108021bd394ca096ae6230`  
**Tipo:** revisione statica del codice e del modello operativo; nessuna esecuzione Goose o modifica runtime.

## 1. Esito

**Il gate `GOOSE_EXECUTION_GATE_PASSED` deve restare `False`.**

La pipeline TAB Git-only e il percorso di synthetic smoke sono stati integrati nella linea draft #123–#125 e la prova sintetica sul dispositivo è riuscita. Questo non dimostra però che il profilo Goose attuale sia pronto a svolgere un task reale: la revisione individua due lacune funzionali prima ancora di considerare l'accettazione del rischio same-UID:

1. il profilo temporaneo disabilita l'estensione Goose `developer` e non configura un'estensione alternativa con accesso limitato alla workspace; non è quindi documentato né verificato un canale con cui Goose possa leggere e modificare i file del task;
2. il profilo temporaneo usato per l'esecuzione reale non riceve una configurazione provider esplicita. Le variabili provider vengono aggiunte soltanto nel percorso sintetico loopback; il percorso reale non dimostra una connessione funzionante al modello.

Aprire ora il kill switch produrrebbe quindi un percorso non sufficientemente verificato e potenzialmente incapace di completare il lavoro. Non va trattato come il semplice passaggio finale dell'automazione.

## 2. Stato dei gate e dei permessi

| Controllo | Stato sulla base revisionata | Significato |
|---|---|---|
| `GOOSE_INVOCATION_GATE_PASSED` | `True`, limitato | Solo `--version`, `run --help` e synthetic smoke fisso su loopback, con flag one-shot |
| `GOOSE_EXECUTION_GATE_PASSED` | `False` | Nessun task TAB reale può essere eseguito |
| `LocalPolicy.allow_goose_execution` | `False` per default | Grant locale indipendente, esterno al checkout |
| `LocalPolicy.allow_publication` | `False` per default | La pubblicazione resta un permesso distinto |
| Merge / deployment | Non autorizzati | Restano fuori dal flusso di esecuzione e pubblicazione |

Il synthetic smoke del 7 dicembre ha eseguito un solo scambio con il responder loopback e ha dichiarato `task_fetched_or_executed: false`. Non verifica provider reale, strumenti di modifica file, task remoto, isolamento OS o pubblicazione.

## 3. Finding della revisione

### F-01 — Profilo task senza capacità workspace verificata (bloccante)

`_isolated_goose_profile()` genera un profilo temporaneo e disabilita le estensioni platform note, inclusa `developer`. Il profilo non registra un'estensione alternativa limitata alla workspace. `execute_goose()` usa lo stesso percorso di creazione del profilo.

Il test `test_isolated_goose_profile_uses_private_path_root_and_disables_extensions` conferma proprio che l'estensione `developer` viene disabilitata. Il test di orchestrazione `test_execution_reuses_prepared_workspace_and_runs_checks_after_synthetic_goose` sostituisce invece `execute_goose` con un mock: dimostra l'ordine del flusso Python, non che Goose possa effettuare modifiche reali ai file.

**Impatto:** non esiste ancora evidenza che l'agente possa svolgere l'attività essenziale di un coding task, cioè ispezionare e modificare i file ammessi. Riabilitare l'estensione Developer standard non è una correzione accettabile: espone strumenti più ampi, incluso accesso al sistema, non limitati alla workspace.

**Correzione richiesta:** mantenere il profilo smoke senza strumenti e progettare un profilo task distinto che esponga esclusivamente un'estensione TAB-owned per operazioni filesystem circoscritte alla workspace. Nessuna shell generica, subprocess, Git, rete, ADB/rish, accesso HOME, policy o metadati `.git`. L'estensione deve applicare autonomamente allowlist locale + scope del task, limiti di file/byte e rifiuto di symlink, hardlink e path traversal. Le operazioni devono usare controlli resistenti alle race (directory descriptor e apertura no-follow dove disponibili), non una semplice verifica testuale del path.

### F-02 — Provider del task reale non configurato né verificato (bloccante)

`_run_goose_process()` costruisce un ambiente minimale. Le impostazioni `GOOSE_PROVIDER`, `GOOSE_MODEL`, `OPENAI_BASE_URL`, `OPENAI_BASE_PATH` e `OPENAI_API_KEY` vengono aggiunte da `_synthetic_provider_environment()` soltanto quando è passato `synthetic_openai_host`. Il synthetic smoke usa tale percorso; `execute_goose()` non passa un endpoint sintetico e non fornisce un provider alternativo.

Il profilo temporaneo non importa la configurazione Goose personale, scelta corretta per non esporre credenziali e dati personali, ma non risulta accompagnato da un provider broker o da credenziali effimere per il task.

**Impatto:** non è dimostrato che Goose possa autenticarsi al provider previsto durante un task reale. Non si deve risolvere riutilizzando o copiando `secrets.yaml`, `auth.env`, `KAI_ROUTER_KEY` o altre credenziali general-purpose nel profilo Goose.

**Correzione richiesta:** definire un provider broker esplicito, con endpoint ristretto, credenziale effimera per la singola esecuzione e segreto upstream trattenuto dal broker. Il protocollo, il provider e il modello devono provenire dalla configurazione locale fidata; task e repository non possono sceglierli. Non registrare token, header o payload sensibili. La raggiungibilità di rete del processo resta comunque non confinata a livello OS e deve essere dichiarata come rischio residuo.

### F-03 — Same-UID e rete non sono confinati a livello OS (bloccante per uso non supervisionato)

Il processo Goose conserva l'UID del Termux principale. Il profilo temporaneo, `cwd`, prompt, ambiente ridotto, timeout e process-group cleanup sono controlli applicativi. Non impediscono a un processo compromesso con lo stesso UID di tentare accessi a file, processi o rete fuori dal perimetro TAB. Il synthetic smoke non prova il contrario.

La decisione D-025 individua Termux principale come target early-alpha e prende atto del rischio same-UID; non costituisce da sola un'autorizzazione a task reali. La documentazione di sicurezza limita l'accettazione esplicita finora registrata al test sintetico controllato.

**Conseguenza:** prima del primo task reale serve una distinta accettazione informata del rischio per l'esecuzione reale, dopo aver mostrato quali asset restano potenzialmente raggiungibili. L'eventuale accettazione non va chiamata sandbox né isolamento OS. In assenza di tale accettazione, il gate resta chiuso.

### F-04 — I flag CLI non sono un canale di autorizzazione indipendente (alto)

`--authorize-goose-execution` e `--acknowledge-unconfined-risk` sono normali flag booleani del processo CLI. Sono utili come conferme esplicite del chiamante, ma non costituiscono da soli un'identità del supervisore o una capability non falsificabile da un altro processo con lo stesso UID.

**Correzione richiesta:** prima di ogni esecuzione supervisionata, mostrare e confermare interattivamente almeno task ID, commit e digest dell'inbox, digest del piano, base SHA, scope effettivo, controlli, limiti e destinazione provider. La conferma deve essere legata esattamente a quei valori e consumata una sola volta. Un task remoto non può generare, riutilizzare o ampliare la conferma. Se il processo non può ottenere una conferma valida, deve fermarsi prima del claim remoto.

Questa misura migliora la supervisione applicativa ma non sostituisce un confine OS.

### F-05 — Esecuzione e pubblicazione possono essere accoppiate nello stesso comando (alto)

La CLI espone `execute TASK_ID --publish`; `execute_task_once()` può quindi invocare il publisher dopo l'esecuzione, se la policy locale consente la pubblicazione. Esiste anche il comando separato `publish TASK_ID`.

**Correzione richiesta:** per il primo rollout rimuovere il percorso combinato `execute --publish`. L'esecuzione deve terminare con report e workspace verificata; la pubblicazione deve restare un comando successivo, con nuova lettura della policy, nuovi controlli e conferma esplicita separata. Il risultato deve essere sempre una branch e una PR draft; mai merge, push a `main` o deployment.

### F-06 — I controlli post-esecuzione sono statici e il secret scan è euristico (medio)

Dopo Goose, TAB richiama i controlli trusted di integrità, scope, sintassi e secret scan. Lo scanner documenta correttamente che i pattern e l'entropia non garantiscono l'individuazione di tutti i segreti. La pipeline non dimostra l'esecuzione sicura dei test contenuti nel repository; eseguirli direttamente in Termux significherebbe eseguire codice non attendibile con lo stesso UID.

**Correzione richiesta:** non eseguire test arbitrari del task sul dispositivo. Prima della pubblicazione usare i controlli trusted già registrati; affidare eventuali test di progetto a CI con permessi e segreti verificati separatamente. Una CI verde non sostituisce la review della diff né autorizza il merge.

### F-07 — Il comportamento fail-closed sugli esiti incerti va preservato (positivo)

`execute_task_once()` registra lo stato incerto in caso di errore di Goose o di controlli post-esecuzione. Il recovery attuale è read-only e non fa retry, cleanup o takeover automatici. La pubblicazione ricontrolla policy, provenienza, base e workspace e registra gli esiti incerti.

Queste proprietà vanno mantenute: dopo timeout, crash, receipt mancante, mismatch o risultato remoto ambiguo non ripetere automaticamente il task e non reclamare nuovamente il claim. Richiedere `inspect-recovery` e revisione umana.

## 4. Architettura raccomandata per il primo task reale

1. **Profilo smoke immutato:** nessun tool, prompt fisso, responder loopback, un turno. Non riutilizzarlo come profilo coding.
2. **Profilo task separato:** provider broker configurato da fonte locale fidata e una sola estensione TAB-owned per leggere, elencare, creare, aggiornare e rimuovere file ammessi nella workspace. Nessun Developer extension standard e nessuna shell.
3. **Policy effettiva:** intersezione fra allowlist locale, scope del task e denylist locale. La policy viene caricata fuori dal checkout e non è modificabile dall'estensione o dal task.
4. **Grant one-shot:** conferma umana legata a task digest, commit inbox, plan digest, base SHA, policy ID e scope effettivo. Qualunque variazione invalida la conferma.
5. **Esecuzione singola foreground:** un task esplicito, un solo processo Goose, limiti di tempo/turni/output, nessun polling esecutivo, scheduler, daemon o retry.
6. **Post-check trusted:** ricostruire la diff dalla workspace snapshot, controllare path/symlink/hardlink, integrità, scope, dimensioni, sintassi e secret scan. Ogni finding blocca la pubblicazione.
7. **Pubblicazione separata:** solo dopo una seconda conferma e grant locale separato; un singolo commit snapshot su branch dedicata e una PR draft verificata.
8. **Nessun merge/deployment:** restano azioni esterne e non automatiche.

L'estensione filesystem deve essere testata con fixture sintetiche e tentativi avversariali: `../`, path assoluti, separatori alternativi, symlink interni/esterni, hardlink, sostituzione durante l'apertura, file speciali, directory sostituite, `.git`, policy e stato TAB. I test devono dimostrare che nessuna chiamata può uscire dalla workspace o ampliare lo scope. Il provider broker deve essere testato senza credenziali reali.

## 5. Sequenza di lavoro e gate

| Passo | Lavoro | Condizione di uscita |
|---|---|---|
| A | Implementare provider broker e profilo task dedicato | Test sintetici dimostrano handshake provider e assenza di credenziali personali |
| B | Implementare estensione filesystem TAB-owned | Suite avversariale completa; nessuna shell o accesso fuori workspace |
| C | Integrare l'estensione con Goose e testare tool-call reali su fixture | Goose modifica solo file fixture; smoke separato resta invariato |
| D | Rafforzare grant one-shot, rimuovere `execute --publish`, aggiungere test CLI | Grant legato ai digest; pubblicazione richiede passaggio separato |
| E | Review cumulativa, CI sulla head esatta, aggiornamento threat model | Nessun finding bloccante aperto |
| F | Presentare al supervisore i rischi residui e richiedere autorizzazione one-shot per un solo task reale | Nessuna esecuzione senza risposta esplicita |
| G | Eseguire il primo task reale supervisionato e ispezionare l'esito | Report, diff e stato claim coerenti; nessun retry automatico |

Il lavoro A–E può essere sviluppato e testato su branch/PR draft senza avviare Goose sul dispositivo, senza cambiare la policy locale e senza modificare Termux/Android. Il passo F richiede una decisione esplicita dell'utente; il passo G richiede una distinta autorizzazione one-shot. La successiva pubblicazione richiede il suo grant e conferma separati.

## 6. Cosa non fare

- Non impostare `GOOSE_EXECUTION_GATE_PASSED = True` come scorciatoia.
- Non riabilitare `developer` o una shell generica nel profilo task.
- Non importare la configurazione Goose personale o copiare segreti nel profilo temporaneo.
- Non usare task remoto, repository o output del modello per modificare LocalPolicy, binario, provider, allowlist o autorizzazioni.
- Non avviare polling che reclama o esegue task; il polling bounded attuale resta read-only.
- Non effettuare retry, takeover, cleanup o recovery mutativo automatico.
- Non unire PR, non aggiornare `main`, non fare merge, deployment o modifiche runtime Termux/Android.

## 7. Stato della revisione

Questa tranche registra i finding e il piano tecnico. Non modifica il codice dell'executor, non apre alcun gate, non modifica la LocalPolicy sul dispositivo, non invoca Goose e non esegue task. Le PR #123, #124 e #125 restano draft e non merged; la nuova revisione è proposta come PR draft stacked sulla #125.

**Conclusione:** la strada verso l'automazione è concreta, ma il prossimo lavoro è rendere il profilo task realmente capace di modificare soltanto la workspace e di parlare con il provider senza ereditare credenziali personali. Solo dopo test sintetici end-to-end, review e conferma esplicita si potrà valutare un primo task reale supervisionato.
