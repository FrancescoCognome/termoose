# TAB — design del primo cluster operativo

**Stato: PROPOSTA — 23 dicembre 2026**

Questo documento traduce le decisioni TAB correnti in un primo cluster concreto di operazioni dichiarative. Non è una decisione architetturale approvata, una specifica runtime definitiva o un'autorizzazione a installare, attivare o eseguire nuove capability.

## 1. Obiettivo

Realizzare il primo incremento utile verso un ciclo di sviluppo assistito:

1. ChatGPT prepara una PR draft e identifica esattamente repository, PR, base SHA e head SHA.
2. GitHub conserva codice, revisione, CI ed evidenze.
3. Una sessione Termux avviata manualmente verifica la richiesta e svolge soltanto operazioni locali già approvate.
4. Una receipt minimizzata, legata agli SHA effettivamente verificati, torna su GitHub.
5. ChatGPT legge il risultato e prepara la successiva iterazione.

Il valore atteso è ridurre progressivamente i passaggi manuali tra ChatGPT e Termux. Il moltiplicatore è cumulativo: ogni operazione deterministica riutilizzabile riduce il costo delle iterazioni successive. Non si assume né si promette una crescita esponenziale matematica.

## 2. Vincoli ereditati

Il design deve rispettare le decisioni D-028, D-029, D-031 e D-032 e le schede canoniche TAB.

- GitHub coordina e conserva evidenze; non concede autorizzazioni al dispositivo.
- La PR draft è l'unità di lavoro, ma commenti, label, testo e file remoti restano input non attendibili.
- Il primo contratto resta fisso e minimale: non introdurre un manifest JSON remoto o un linguaggio di workflow.
- Le operazioni sono identificate da ID locali esplicitamente allowlisted e parametri tipizzati.
- Repository, PR, base ref/SHA e head ref/SHA sono verificati prima di ogni fase e nuovamente prima della pubblicazione.
- Policy, registry ed entrypoint fidati risiedono fuori dal checkout della PR e non possono essere modificati dal task.
- Nessuna shell, argv, script inline, comando, profilo, percorso o URL arbitrario proveniente da GitHub.
- READ e PUBLISHER restano separati. Il READ può essere usato soltanto dal processo Git trusted di fetch, tramite il canale bounded già previsto; viene eliminato prima dell'audit. Il PUBLISHER resta nel processo trusted di pubblicazione. Nessun token raggiunge auditor, codice PR, test o build.
- Nessun merge, push a `main`, deployment, modifica al dispositivo o upload generico.
- Nessun polling, webhook, scheduler, dispatcher generale, Goose o esecuzione automatica di codice PR.
- Worktree, PRoot, Python isolated mode, timeout e ambiente ridotto non sono sandbox OS. Il rischio same-UID e l'egress non isolato restano limiti espliciti.

La prova B2 fixed-byte su #209 dimostra soltanto l'eccezione manuale per il blob già approvato. Non abilita questo cluster né apre i gate generali.

## 3. Primo cluster proposto: `TAB-PR-REVIEW-1`

**Scopo:** raccogliere una revisione locale ripetibile e pubblicare, solo se autorizzato, una receipt redatta per una singola PR e una singola revisione immutabile.

### Identità vincolante del cluster

Il contesto locale deve contenere:

- repository esatto: `FrancescoCognome/termoose`;
- numero PR positivo;
- base ref `main` e base SHA completa;
- head ref e head SHA completa;
- elenco esatto degli operation ID inclusi;
- versione/hash della policy locale;
- scadenza e stato del grant locale, se e quando il meccanismo sarà specificato.

Ogni SHA deve essere un identificatore Git completo e validato. Il cluster non può passare a una nuova head: qualsiasi variazione di base, head, repository, PR, stato o draft invalida il grant e richiede una nuova selezione e autorizzazione locale.

### Registro locale candidato

Gli ID seguenti sono nomi proposti per la specifica; non sono registrati, implementati o invocabili oggi.

| Operation ID proposto | Classe | Effetto ammesso | Limiti |
|---|---|---|---|
| `tab.pr.snapshot.v1` | R — lettura | Legge metadati PR, stato/draft, repository, base/head, label e nomi dei file modificati | Nessuna scrittura; parametri e risposta bounded; nessuna fiducia nel testo descrittivo |
| `tab.pr.prepare_audit.v1` | M — scrittura locale circoscritta | Recupera il commit esatto e crea il workspace detached nell'area TAB privata | Scrive soltanto nella cache/worktree TAB dedicata; non modifica il checkout principale e non esegue file, hook, build o script della PR; nessuna cancellazione automatica del workspace |
| `tab.pr.audit_trusted.v1` | R — audit | Invoca esclusivamente l'auditor trusted installato separatamente | Il codice auditor non proviene dalla PR; nessun test o comando richiesto dalla PR; esito `findings` distinto da `clean` |
| `tab.pr.publish_report.v1` | M — pubblicazione circoscritta | Pubblica il report redatto, ne verifica il read-back e gestisce la label `tab:ready` secondo il lifecycle già implementato | Solo se l'ID è incluso nel grant; PUBLISHER separato; payload trusted; nessun upload. Il grant deve includere esplicitamente POST commento, DELETE label e l'eventuale POST di riaccodamento condizionato dopo head race; nessun retry del commento |
| `tab.pr.reconcile_receipt.v1` | R — riconciliazione | Rilegge PR, label e commenti per classificare un esito incerto | Solo GET; nessun POST/DELETE e nessun richiamo a helper che possa riaccodare la label; nessun retry automatico |

La prima prova integrata dovrebbe usare `snapshot`, `prepare_audit` e `audit_trusted`. La preparazione del workspace è una scrittura locale reversibile e deve essere inclusa nel grant; non è una lettura pura. La pubblicazione è un'operazione distinta e opzionale, da includere esplicitamente nel cluster autorizzato con tutti i suoi effetti sulla label. La riconciliazione serve soltanto dopo un esito ambiguo e non autorizza un retry.

### Parametri ammessi

Per la prima versione i soli parametri variabili sono:

- `pr_number`: intero positivo entro un limite definito localmente;
- `expected_base_sha`: SHA Git completo;
- `expected_head_sha`: SHA Git completo.

Repository, base ref, branch ammessi, auditor, profilo, timeout, limiti di output, directory di lavoro, endpoint e schema della receipt sono configurazione locale. Non sono sovrascrivibili da parametri remoti. Non si accettano path, URL, comandi, argomenti o nomi di profilo remoti.

## 4. Flusso e macchina a stati

```text
DISABLED
  └─ attivazione manuale locale e grant circoscritto
       ↓
GRANTED (una PR + base SHA + head SHA + operation ID esatti)
       ↓
PREFLIGHTED
       ↓
SNAPSHOT_VERIFIED
       ↓
WORKSPACE_PREPARED
       ↓
AUDIT_COMPLETED (clean | findings | blocked | error)
       ├─ nessuna pubblicazione → COMPLETE_LOCAL
       └─ publish_receipt incluso e autorizzato
             ↓
          RECEIPT_POSTED
             ↓
          RECEIPT_READ_BACK
             ↓
          COMPLETE
```

Qualunque mismatch, scadenza, cambio di SHA, perdita del lock, stato non riconciliabile o errore di integrità conduce a `BLOCKED`. Non si riprende automaticamente da uno stato ambiguo. L'eventuale recovery è un'operazione separata di sola lettura e richiede decisione umana prima di ogni nuova mutazione.

Il completamento dell'audit non implica `clean`: `findings` è un risultato valido e deve essere riportato come tale. La pubblicazione della receipt non trasforma l'esito dell'audit.

## 5. Autorizzazione locale

La direzione discussa prevede un'attivazione manuale sul telefono, default `DISABLED`, con grant limitato a un cluster dichiarativo e a una singola identità PR/base/head. È stata discussa una durata iniziale di 20 minuti senza rinnovo automatico; durata, modalità di conferma, storage, nonce e consumo atomico non costituiscono ancora una specifica finale.

Prima dell'implementazione occorre decidere e testare almeno:

1. come l'utente vede l'identità completa del cluster prima di autorizzarlo;
2. come il grant viene creato localmente e protetto da task e checkout;
3. come viene impedita la modifica o la sostituzione del grant da parte di input remoti;
4. come si consuma ogni operation ID e come si gestiscono crash e concorrenza;
5. come scadenza e revoca diventano effettive anche dopo riavvio;
6. se la pubblicazione richiede un consenso separato immediatamente prima del POST;
7. come si dimostra che nessun retry può duplicare effetti.

Un commento GitHub, una review APPROVED, una label o una frase in una PR non sono un grant. Nessun token o segreto è parte del grant.

## 6. Stato dei componenti esistenti

Il cluster deve riusare prima di tutto i componenti già presenti, senza duplicare il percorso:

- `pr_queue.py` / `pr_queue_cli.py`: intake PR read-only e controlli di eleggibilità;
- `pr_worktree.py`: preparazione detached sul commit esatto;
- `pr_audit.py` e auditor trusted installato separatamente: audit read-only;
- `pr_verifier_cli.py`: orchestrazione esistente del percorso B3;
- `pr_report_publisher.py`: pubblicazione esplicita di report/receipt redatti con controlli e read-back;
- `bridge_smoke_cli.py`: eccezione separata D-029, non generalizzabile.

Questi componenti non equivalgono a un dispatcher per cluster. Il fatto che i file PR siano trattati come dati e non importati/eseguiti riduce il rischio, ma non crea un confine OS: Git e l'auditor trusted elaborano contenuti controllati da una fonte non attendibile sotto l'UID Termux. Il cluster conserva quindi il rischio same-UID e l'assenza di un egress firewall generale; se questo rischio non è accettato per l'audit read-only precisamente circoscritto, la fase locale deve restare disabilitata. Il publisher attuale non esegue soltanto un POST di receipt: dopo il read-back elimina `tab:ready` e, in un caso ristretto di head race rilevato dopo la DELETE, può riaggiungere la label dopo un nuovo preflight. Questi effetti devono essere tutti elencati nell'operation ID e nel grant; non descrivere il percorso come receipt-only. Un'eventuale riconciliazione separata deve essere GET-only e non invocare helper che mutano GitHub. Prima di collegare i componenti occorre una review puntuale di label lifecycle, marker one-shot, lock locale e stati incerti. Il lock corrente coordina soltanto processi sullo stesso HOME: non esiste lock distribuito né garanzia exactly-once tra dispositivi. Il primo cluster deve quindi essere limitato a una sola sessione Termux locale e non può essere avviato in parallelo da un secondo dispositivo sulla stessa PR/revisione. Non modificare il verifier durante F8.

## 7. Fuori dal primo cluster

Sono esclusi:

- esecuzione di test, build o script presenti nella PR;
- esecuzione di codice arbitrario del commit;
- installazione di dipendenze o accesso a package manager;
- shell, terminale remoto, comandi o argv liberi;
- modifiche a file del checkout principale o a dati personali;
- scrittura su `main`, merge, force-push, release o deployment;
- cancellazione di branch o file;
- upload di artefatti generici;
- polling, webhook, relay persistente, scheduler o trigger automatici;
- invocazione di Goose o di altri agenti;
- apertura dei gate generali TAB/Goose.

L'esecuzione di test/build su contenuto PR potrà essere valutata in un cluster successivo soltanto dopo una dimostrazione indipendente di isolamento OS ed egress adeguati, oppure dopo una decisione esplicita e informata su una singola operazione e sul rischio same-UID. Worktree e ambiente ridotto non soddisfano quel requisito.

## 8. Sequenza di realizzazione proposta

| Fase | Lavoro | Condizione di ingresso | Evidenza richiesta |
|---|---|---|---|
| A | Chiudere F8 e acquisire la revisione indipendente della documentazione | Checklist finale del supervisore e riconciliazione prevista | Stato F8 formalizzato dal supervisore |
| B | Review e hardening mirato del verifier | F8 chiusa e nuova autorizzazione del proprietario | PR dedicata, test mirati, review e CI |
| C | Specifica finale del grant/cluster | Contratto e rischi revisionati | Schema locale, state machine, threat analysis, casi di recovery |
| D | Implementazione mock/offline | Specifica approvata e branch dedicato | Test su mismatch SHA, input ostile, replay, crash, concorrenza, revoca e scadenza |
| E | Prova read-only manuale su Termux | Build verificata, autorizzazione esplicita e preflight dispositivo | Receipt locale/GitHub legata alla versione e agli SHA esatti |
| F | Pubblicazione circoscritta | Separazione credenziali e percorso POST/read-back verificati | Receipt redatta, read-back esatto e gestione degli esiti incerti |
| G | Valutazione di un cluster successivo | Evidenze precedenti e gate OS/egress appropriati | Decisione separata; nessuna espansione implicita |

Le fasi A e B non vengono saltate perché Claude è temporaneamente indisponibile. Le attività di design e test sintetici possono procedere in parallelo, ma non autorizzano implementazione del verifier o modifiche al dispositivo.

## 9. Criteri di accettazione del primo cluster

Prima di definirlo implementabile, la review deve dimostrare:

- ogni operation ID ha schema chiuso, classe di rischio, precondizioni, effetti e output documentati;
- nessun input remoto può cambiare registry, policy, entrypoint, target, profilo o autorizzazione;
- la stessa PR con head o base diversi viene bloccata prima di ogni effetto;
- una PR chiusa, non draft, di altro repository o con base diversa viene bloccata;
- nessun codice, hook, build o test della PR viene eseguito;
- auditor e publisher sono sorgenti trusted separate;
- il READ è disponibile soltanto al fetch Git trusted e viene azzerato prima dell'audit; il PUBLISHER non viene passato a processi figli; nessuna credenziale raggiunge auditor, codice PR, test o build;
- output e receipt sono bounded, redatti e legati agli SHA;
- un POST ambiguo non viene ripetuto e può essere riconciliato con un'operazione GET-only;
- ogni mutazione label (DELETE e l'eventuale POST condizionato di riaccodamento) è esplicita nel registry e nel grant;
- crash, doppia invocazione, concorrenza e scadenza non producono una seconda esecuzione o pubblicazione;
- CI mock/offline passa sulla head esatta;
- una prova Termux, se autorizzata, è documentata separatamente e non viene dedotta dalla CI Linux.

## 10. Governance GitHub — prerequisito separato

La ricognizione live del 23 dicembre 2026 ha rilevato nel payload del branch `main` `protected=false`, `protection.enabled=false` e required-status-checks con enforcement `off` e lista contesti vuota; l'endpoint rulesets restituisce `[]`. La lettura diretta dell'endpoint dettagliato branch-protection restituisce 403 al connector, quindi i dettagli completi non sono verificabili con questa connessione. Sono inoltre abilitati merge commit, squash e rebase, mentre `CONTRIBUTING.md` prescrive merge commit e vieta squash/rebase. Non sono state modificate impostazioni.

Prima di ampliare privilegi o automazione, proporre una modifica di governance separata che:

- richieda PR per modificare `main`;
- richieda il controllo CI corretto e verificato sulla head della PR;
- impedisca force-push e cancellazione di `main`;
- allinei le modalità di merge abilitate alla policy documentata;
- definisca bypass amministrativi e regole per gli attori autorizzati.

La configurazione va verificata con lettura indipendente dopo l'eventuale approvazione. Non modificare branch protection, rulesets o impostazioni di merge nell'ambito di questo design.

## 11. Decisioni ancora aperte

Non risolvere per supposizione:

- se il primo cluster debba fermarsi all'audit locale o includere la pubblicazione con l'intero lifecycle della label;
- durata definitiva del grant e meccanismo di revoca/consumo atomico;
- schema preciso della receipt e limiti numerici di input/output;
- eventuale requisito di isolamento aggiuntivo per l'auditor trusted;
- permessi GitHub futuri: il PAT PUBLISHER attuale ha `Issues: write` repository-wide; l'allowlist applicativa non restringe lo scope GitHub;
- comportamento di governance e bypass amministrativi;
- condizioni per un successivo cluster di test/build.

## 12. Stato e autorizzazioni

Alla data di questo documento:

- **PROPOSTO:** design `TAB-PR-REVIEW-1` e operation ID candidati.
- **IMPLEMENTATO:** componenti TAB elencati nella documentazione canonica, con i rispettivi limiti.
- **TESTATO / VERIFICATO:** soltanto le evidenze già registrate nelle schede TAB e nelle receipt GitHub; questo documento non aggiunge test.
- **NON IMPLEMENTATO:** grant/arming del cluster, dispatcher per cluster, consumo atomico delle capability e workflow multi-step generico.
- **NON AUTORIZZATO:** hardening del verifier prima della chiusura F8 e nuova autorizzazione; esecuzione di codice PR, polling, dispatcher generale, Goose e modifiche al dispositivo.

Questo design non modifica decisioni, policy, gate o comportamento runtime. Ogni fase implementativa richiede scope, review e autorizzazione coerenti con le istruzioni di progetto.
