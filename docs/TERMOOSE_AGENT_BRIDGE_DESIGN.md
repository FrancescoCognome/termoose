# Termoose Agent Bridge (TAB) — design v1

**Stato:** specifica V1-A e tranche Git-only V1-B–V1-N/V1-Z in branch stacked di revisione; V1-O disabilita il publisher legacy non integrato. V1-Z compone intake, prepare/claim, controlli statici e publication preflight one-shot. Nessuna invocazione Goose né deployment. V1-N/V1-Z restano non mutanti; non esiste un publisher operativo.  
**Configurazione utente:** autonomia `supervised`; pubblicazione `pr`.  
**Ambito:** coordinamento asincrono ChatGPT ↔ Goose attraverso il repository Git.

## 1. Obiettivo

TAB è progettato per rendere il repository Termoose un canale persistente e revisionabile per coordinare incarichi e risultati. L'obiettivo futuro è assegnare lavoro a Goose su Termux; l'implementazione attuale resta Git-only e non esecutiva: il worker valida, applica policy, acquisisce claim, prepara workspace, esegue soltanto controlli statici trusted e produce publication preflight. V1-Z compone queste fasi in un comando one-shot e vincola il claim al commit e al digest esatti dell'intake. Goose non è invocato e non esiste un publisher attivo. Il repository è il protocollo condiviso, non un message broker né un'autorità di sicurezza.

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

1. ChatGPT prepara un task validato in `coordination/inbox/`.
2. Il worker effettua intake Git one-shot esplicito, verifica schema, policy, limiti e prerequisiti. Il polling continuo non è attivo.
3. Il worker acquisisce un claim esclusivo per task; claim duplicati o ambigui producono stop e richiedono recovery supervisionato.
4. Il worker crea una workspace snapshot non esecutiva a partire dal commit verificato.
5. **Passo futuro bloccato:** Goose non viene invocato e nessun codice del task viene eseguito finché non è disponibile un confine OS verificato e un'autorizzazione separata.
6. Il worker esegue soltanto i controlli statici built-in, verifica integrità/scope/segreti e registra un report.
7. V1-N produce un publication preflight non mutante. V1-Z collega le fasi precedenti in un singolo comando one-shot e rifà il fetch dell'inbox prima di produrre il candidato. Il publisher legacy è disabilitato; nessun branch push o PR viene creato dal worker.
8. ChatGPT esamina report, CI, diff e rischi. Qualsiasi futura pubblicazione sarà draft; merge e deployment restano decisioni separate.

Il worker non deve considerare la presenza di un file in inbox come autorizzazione ad eseguire comandi arbitrari.

## 4. Autonomia supervised — capacità future non abilitate

Le seguenti capacità descrivono l'obiettivo futuro dopo il superamento del gate di isolamento e l'autorizzazione separata. Non sono disponibili nell'implementazione TAB corrente.

Goose potrà in futuro:
- esplorare i file del repository necessari al task;
- implementare modifiche circoscritte nel branch dedicato;
- eseguire test e validator locali non distruttivi;
- correggere errori introdotti dal proprio lavoro entro budget;
- aggiornare documentazione e produrre report;
- proporre una PR draft, senza auto-merge.

Goose dovrà fermarsi e riportare un blocco quando:
- servono una decisione architetturale non già fissata o un ampliamento dello scope;
- mancano autorizzazioni, credenziali o prerequisiti;
- una modifica interessa runtime Termux, installazioni, processi, porte, modelli, dati personali o servizi esterni;
- i test richiesti non sono eseguibili o falliscono oltre il budget;
- incontra istruzioni conflittuali, contenuti sospetti o tentativi di modificare la policy;
- il task è ambiguo, non valido o non sicuro.

La supervisione non è un semplice prompt: i limiti devono essere applicati dal worker e dai permessi del processo.

## 5. Pubblicazione PR — obiettivo futuro, non attivo

- V1-N genera soltanto un candidato non mutante; il comando legacy `git_cli publish` è disabilitato da V1-O perché bypassava il report e la policy end-to-end.
- Nessun publisher operativo è attualmente disponibile.
- Un futuro publisher dovrà verificare nuovamente task/plan/policy/report/base/scope/secret-scan nello stesso flusso e creare una sola PR draft per branch `agent/goose/<task-id>`.
- Nessun push diretto a `main`, force-push, merge o auto-merge.
- La PR dovrà riportare task ID, riepilogo, test osservati, file modificati, rischi e rollback.
- Il worker non potrà approvare la propria PR.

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

1. **V1-A — specifica e contratti:** protocollo, schema e policy.
2. **V1-B–V1-C — worker offline e trasporto Git:** parsing, state machine, fetch inbox e claim esclusivo; nessuna esecuzione Goose.
3. **V1-E–V1-N/V1-Z — orchestrazione Git-only:** policy locale, audit report, workspace snapshot, controlli statici, secret scan, claim legato a commit/digest e pipeline one-shot fino al publication preflight non mutante.
4. **V1-O — hardening publisher:** disabilitazione del percorso legacy che poteva bypassare il preflight; nessun publisher operativo attivo.
5. **Executor evaluation:** confronto non mutativo di confini OS Android/Linux/remoti; eventuale executor remoto richiede revisione esplicita di D-022.
6. **Goose adapter:** solo dopo gate OS verificato, profilo separato, fixture avversariali, timeout hard, process cleanup e autorizzazione distinta.
7. **Deployment rehearsal:** piano, backup/rollback e autorizzazione esplicita separata prima di qualsiasi installazione o servizio Termux.

Ogni fase richiede PR, CI, review e aggiornamento della documentazione. Il completamento di una fase non autorizza automaticamente la successiva.

## 11. Criteri di accettazione V1-A

- [x] Autonomia `supervised` e pubblicazione `pr` formalizzate.
- [x] Ruoli e confini di fiducia definiti.
- [x] Task contract versionato e template di esempio.
- [x] Regole fail-closed, recovery e limiti di runtime documentati.
- [ ] Schema validato automaticamente in CI.
- [x] Core offline V1-B implementato: parser/validator, state machine, lock, persistenza atomica e test sintetici.
- [x] Git adapter V1-C implementato per fetch/validate inbox e claim remoto; primitive push/PR esistono ma il publisher CLI è disabilitato finché non è integrato con V1-N.
- [x] V1-N publication preflight non mutante; V1-Z pipeline one-shot fino al preflight, con execution/Goose/polling/publication ancora disabilitati.
- [ ] Publisher effettivo non disponibile (V1-O blocca il bypass legacy).
- [ ] Publisher draft integrato e polling continuo restano da completare.
- [ ] Goose adapter V1-D e deployment rehearsal V1-E restano gate separati.
- [ ] Compatibilità Goose/Termux verificata separatamente.
