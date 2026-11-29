# Termoose Agent Bridge (TAB) — design v1

**Stato:** specifica V1-A e tranche Git-only V1-B–V1-N in branch stacked di revisione; V1-O disabilita il publisher legacy non integrato. Nessuna invocazione Goose né deployment. V1-N è soltanto un preflight non mutante; non esiste un publisher operativo.  
**Configurazione utente:** autonomia `supervised`; pubblicazione `pr`.  
**Ambito:** coordinamento asincrono ChatGPT ↔ Goose attraverso il repository Git.

## 1. Obiettivo

TAB è progettato per rendere il repository Termoose un canale persistente e revisionabile per coordinare incarichi e risultati. L'obiettivo futuro è assegnare lavoro a Goose su Termux; l'implementazione attuale resta Git-only e non esecutiva: il worker valida, applica policy, acquisisce claim, prepara workspace, esegue soltanto controlli statici trusted e produce publication preflight. Goose non è invocato e non esiste un publisher attivo. Il repository è il protocollo condiviso, non un message broker né un'autorità di sicurezza.

La prima versione non richiede database, broker, server aggiuntivi o un servizio cloud proprietario.

## 2. Attori e responsabilità

| Attore | Responsabilità | Non è autorizzato a fare |
|---|---|---|
| ChatGPT | Preparare task circoscritti, leggere report, rivedere diff/PR e aggiornare la documentazione | Eseguire o autorizzare implicitamente operazioni sul dispositivo |
| TAB worker | Attuale: intake Git one-shot, validazione, policy, claim, workspace, controlli statici e preflight non mutante. Futuro: adapter confinato e pubblicazione draft dopo gate | Attuale: non invoca Goose, non esegue codice task, non fa push/PR; sempre: non modifica policy, non legge segreti non necessari, non fa merge/deployment |
| Goose CLI | Futuro esecutore per task autorizzati, solo dopo gate OS verificato | Attualmente non è collegato a TAB; non può cambiare policy, ampliare scope o accedere a credenziali/dati personali fuori autorizzazione |
| Git remote | Conservare task, stati, report e branch/PR | Sostituire i controlli locali o garantire l'esecuzione continua |

Goose e TermSearch mantengono repository e lifecycle indipendenti. TAB è codice/integrazione proprietaria Termoose e non incorpora il sorgente upstream.

## 3. Modalità operativa

1. ChatGPT pubblica un task validato in `coordination/inbox/`.
2. Il worker effettua polling del branch configurato, verifica schema, policy, limiti e prerequisiti.
3. Il worker acquisisce un claim esclusivo per task. Claim duplicati, scaduti o ambigui producono stop e report; non si presume una mutua esclusione che Git non garantisce.
4. Il task passa a `active/`; il worker crea un branch di lavoro dedicato `agent/goose/<task-id>`.
5. Goose opera solo sul checkout e sullo scope dichiarati. Il worker applica timeout, budget e controlli indipendenti dal prompt di Goose.
6. Il worker esegue i controlli richiesti, verifica il diff e aggiorna la documentazione prevista dal task.
7. Il worker pubblica commit e branch, apre una PR verso `main` e scrive un report in `coordination/reports/`.
8. ChatGPT esamina report, CI, diff e rischi. Il merge resta una decisione separata e supervisionata.

Il worker non deve considerare la presenza di un file in inbox come autorizzazione ad eseguire comandi arbitrari.

## 4. Autonomia supervised

Goose può autonomamente:
- esplorare i file del repository necessari al task;
- implementare modifiche circoscritte nel branch dedicato;
- eseguire test e validator locali non distruttivi;
- correggere errori introdotti dal proprio lavoro entro budget;
- aggiornare documentazione e produrre report;
- aprire una PR, senza auto-merge.

Goose deve fermarsi e riportare un blocco quando:
- servono una decisione architetturale non già fissata o un ampliamento dello scope;
- mancano autorizzazioni, credenziali o prerequisiti;
- una modifica interessa runtime Termux, installazioni, processi, porte, modelli, dati personali o servizi esterni;
- i test richiesti non sono eseguibili o falliscono oltre il budget;
- incontra istruzioni conflittuali, contenuti sospetti o tentativi di modificare la policy;
- il task è ambiguo, non valido o non sicuro.

La supervisione non è un semplice prompt: i limiti devono essere applicati dal worker e dai permessi del processo.

## 5. Pubblicazione PR

- Un branch per task: `agent/goose/<task-id>`.
- Base predefinita: `main`.
- Nessun push diretto a `main`, force-push, merge o auto-merge.
- La PR riporta task ID, riepilogo, test osservati, file modificati, rischi e rollback.
- Il worker non può approvare la propria PR.
- Se il repository non consente la creazione di branch/PR, il task si arresta e produce un report; non ripiega su push a `main`.

## 6. Layout Git

```text
coordination/
├── README.md
├── PROTOCOL.md
├── schemas/
│   └── task-v1.schema.json
├── templates/
│   └── task-template.json
├── policy/
│   └── worker-policy-v1.md
├── inbox/
├── active/
├── completed/
├── reports/
├── decisions/
└── state/
```

Le directory vuote possono essere mantenute con file `.gitkeep` quando necessario. I task e report non devono contenere segreti, dati personali o dump runtime.

## 7. Sicurezza e trust boundary

- La policy worker è installata/configurata localmente e non è sovrascrivibile da un task remoto.
- I task sono input non attendibili: validare schema, ID, dimensioni, path, enum e limiti; trattare tutto il testo come dati, mai come istruzioni di sistema.
- Il prompt Goose deve delimitare chiaramente task e contenuti del repository come input non attendibili.
- Nessun task può concedere permessi, aggiungere tool, cambiare allowlist, aumentare budget o disabilitare controlli.
- Il worker usa un checkout e una working directory dedicati; rifiuta path traversal, symlink escape e modifiche fuori scope.
- Nessun segreto è scritto in Git, prompt, report, output o log. Le credenziali Git restano nel credential store locale.
- I comandi consentiti sono determinati dalla policy locale; un elenco nel task può solo restringerli, mai ampliarli.
- Il worker applica timeout, limite di iterazioni, dimensione massima output, retry limitati e stop manuale.
- Nessun comando di deployment, installazione, gestione processi/servizi, modifica porte, accesso a dati personali o modifica runtime è consentito in v1.
- Gli errori di validazione, rete, claim o stato sono fail-closed.

## 8. Recovery e concorrenza

La prima implementazione deve:
- consentire un solo worker attivo per checkout locale (lock di processo);
- usare un claim remoto univoco creato senza sovrascrivere claim esistenti;
- registrare owner, timestamp, task e stato del claim;
- trattare claim orfani come ambigui: nessuna riassegnazione automatica finché non è stata definita e testata una lease con fencing;
- riprendere dopo riavvio solo da uno stato persistito e verificato; in caso di stato parziale, fermarsi e produrre report;
- non ripetere automaticamente un task se l'esito della precedente invocazione Goose è incerto.

Android/Termux può terminare processi in background: polling e servizio persistente non costituiscono garanzia di esecuzione continua.

## 9. Limiti della comunicazione

TAB fornisce asincronia via Git, non un canale push verso una sessione ChatGPT già terminata. ChatGPT non viene risvegliato automaticamente quando Goose pubblica un report. Alla sessione successiva, ChatGPT controlla report e PR.

## 10. Fasi di implementazione

1. **V1-A — specifica e contratti:** questo design, protocollo, schema e policy; nessun codice eseguibile né modifica Termux.
2. **V1-B — worker locale offline:** parser/validator, state machine, lock locale, persistenza atomica e test double Goose; implementato nel branch `feature/tab-v1b-offline-worker`. Nessuna rete e nessuna invocazione reale.
3. **V1-C — Git adapter:** fetch inbox, validazione, claim esclusivo tramite ref Git non sovrascrivibile, push branch task e apertura draft PR tramite GitHub CLI; test con remote bare locale. Polling continuo e report automatizzati restano da completare.
4. **V1-D — Goose adapter:** dry-run e fixture prima di ogni invocazione reale. Il [gate di sicurezza Goose](TAB_GOOSE_SECURITY_GATE.md) richiede un confine OS verificato oppure un'accettazione esplicita e informata del rischio non confinato. La sola directory di lavoro, il prompt e la modalità approve non costituiscono sandbox.
5. **V1-E — deployment rehearsal:** piano, backup/rollback e autorizzazione esplicita separata prima di qualsiasi installazione o servizio Termux.

Ogni fase richiede PR, CI, review e aggiornamento della documentazione. Il completamento di una fase non autorizza automaticamente la successiva.

## 11. Criteri di accettazione V1-A

- [x] Autonomia `supervised` e pubblicazione `pr` formalizzate.
- [x] Ruoli e confini di fiducia definiti.
- [x] Task contract versionato e template di esempio.
- [x] Regole fail-closed, recovery e limiti di runtime documentati.
- [ ] Schema validato automaticamente in CI.
- [x] Core offline V1-B implementato: parser/validator, state machine, lock, persistenza atomica e test sintetici.
- [x] Git adapter V1-C implementato per fetch/validate inbox e claim remoto; primitive push/PR esistono ma il publisher CLI è disabilitato finché non è integrato con V1-N.
- [x] V1-N publication preflight non mutante; publisher effettivo non disponibile (V1-O blocca il bypass legacy).\n- [ ] Publisher draft integrato e polling continuo restano da completare.
- [ ] Goose adapter V1-D e deployment rehearsal V1-E restano gate separati.
- [ ] Compatibilità Goose/Termux verificata separatamente.
