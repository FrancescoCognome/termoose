# TAB — protocollo Git v1 (legacy)

**Stato:** protocollo storico inbox JSON / claim, nato per il percorso Goose-centered. Non è il task envelope del primo alpha PR-driven. La decisione D-026 e i documenti `docs/archive/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md` e `docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md` prevalgono per il percorso corrente: la PR draft identifica il lavoro e il commit SHA; TAB usa operation ID/profili locali allowlisted. Goose resta facoltativo e differito.

Il protocollo seguente è conservato per compatibilità, audit storico e riuso selettivo. Non attiva task execution, polling o Goose.

## 1. Formato e naming

Un task è un file JSON UTF-8 conforme a `schemas/task-v1.schema.json`, denominato `<task_id>.json`.

- Inbox: `coordination/inbox/TAB-YYYYMMDD-NNN.json`
- Active: `coordination/active/<task_id>.json`
- Completed: `coordination/completed/<task_id>.json`
- Report: `coordination/reports/<task_id>.md`
- Claim: ref remoto univoco `refs/heads/tab/claims/<task_id>` (nessuna sovrascrittura).

Gli ID sono immutabili e non riutilizzabili. Un task non può cambiare contenuto dopo l'acquisizione: le correzioni richiedono un nuovo task o una revisione esplicita prima del claim.

## 2. Stati

`pending → claimed → running → review → completed`

Stati terminali alternativi: `blocked`, `failed`, `cancelled`.

- `pending`: presente in inbox, non acquisito.
- `claimed`: claim esclusivo acquisito; task spostato logicamente in active.
- `running`: Goose è stato avviato dal worker.
- `review`: branch/PR e report pubblicati; attende supervisione.
- `completed`: supervisore ha accettato il risultato (non equivale a merge).
- `blocked`: necessita input, permesso o decisione.
- `failed`: errore non recuperabile o budget esaurito.
- `cancelled`: annullato prima dell'avvio o arrestato in modo controllato.

Il worker non può auto-promuovere `review` a `completed`, né inferire accettazione dal merge o dalla chiusura della sessione.

## 3. Acquisizione e claim

1. Leggere il task da remote e validare schema, ID, timestamp, branch target e limiti. `requested_checks` contiene esclusivamente identificatori (`[a-z][a-z0-9_-]{0,63}`), mai comandi o stringhe shell.
2. Verificare che non esistano già claim o stati incompatibili.
3. Creare il ref claim univoco con operazione create-if-absent. Un ref già esistente significa claim non acquisito; non aggiornare né forzare.
4. Scrivere la copia in `active/` con stato `claimed`, claim ID e timestamp.
5. Se il passaggio a active fallisce o il risultato remoto è incerto, interrompere: non avviare Goose.
6. Registrare lo stato locale in modo atomico e non segreto.

La creazione del ref deve essere realmente non sovrascrivente nel Git adapter. Un normale push che possa aggiornare un ref esistente non soddisfa il requisito. Il claim non è una lease: claim orfani restano bloccati fino a recovery supervisionato. Non è previsto takeover automatico in v1.

## 4. Esecuzione

- Creare un branch `agent/goose/<task_id>` dal commit base dichiarato e verificato.
- Usare un checkout/working directory dedicati e puliti.
- Consentire a Goose di modificare soltanto i path inclusi nello scope; la policy locale può restringere ulteriormente.
- Non eseguire comandi di rete, deployment, installazione, gestione processi o accesso a dati personali in v1.
- Timeout e budget provengono dalla policy locale; valori del task possono soltanto essere più restrittivi.
- Ogni retry richiede prova che il precedente processo sia terminato e che non abbia già pubblicato effetti. Se l'esito è incerto, passare a `blocked`.

## 5. Test e pubblicazione

Prima della pubblicazione:
- eseguire i test dichiarati, se consentiti dalla policy;
- eseguire il validator repository;
- verificare diff, file fuori scope, segreti e dati personali;
- registrare test superati, falliti, saltati e non eseguibili senza inventare esiti.

Pubblicare commit sul branch task e aprire PR verso `main`. Mai push a `main`, force-push, merge o auto-merge. Se la PR non può essere aperta, conservare il report di errore e fermarsi senza cambiare strategia di pubblicazione.

## 6. Report

Il report Markdown deve contenere:
- task ID e stato finale;
- branch, commit base, commit prodotto e PR URL (se creati);
- sintesi delle modifiche;
- file toccati;
- comandi/test eseguiti con esito osservato;
- test non eseguiti e motivazione;
- limiti, rischi, blocchi e decisioni richieste;
- dichiarazione esplicita: nessun deployment runtime, salvo autorizzazione distinta (non prevista in v1).

Non riportare environment, token, prompt privati non necessari, output contenenti dati personali o log integrali.

## 7. Cancellazione e arresto

La cancellazione è un'azione esplicita del supervisore. Il worker controlla lo stato prima dell'avvio e prima della pubblicazione. Se Goose è in esecuzione, l'arresto deve essere limitato al processo posseduto dal worker; non usare process killing generico. L'esito incerto richiede stato `blocked` e intervento manuale.

## 8. Compatibilità e versionamento

Ogni task dichiara `schema_version: "1.0"`. Campi obbligatori non si rimuovono nella stessa major. Campi opzionali nuovi devono avere default documentati. Il worker rifiuta versioni sconosciute e proprietà non previste, per evitare interpretazioni permissive.



## 9. Modello PR-driven ChatGPT-led — decisione D-026

Il protocollo JSON v1 sopra descritto resta il contratto della linea TAB legacy Goose-centered; non è il protocollo operativo del primo alpha ChatGPT-led. Per il primo alpha, la PR draft GitHub diventa l'unità di lavoro e la head SHA è l'identità immutabile del codice da verificare.

- ChatGPT crea/aggiorna branch, codice e PR draft; assegna `tab:ready` solo quando criteri e profili richiesti sono definiti.
- TAB elenca soltanto PR draft/open del repository allowlisted con `tab:ready`, valida base/head SHA e policy locale, quindi verifica un worktree dedicato al commit esatto.
- Le richieste di verifica possono selezionare solo ID di profili già presenti nel catalogo trusted locale; mai comandi, argv, script, URL o path assoluti.
- TAB pubblica commento di report e label di stato legati a PR + head SHA. Un nuovo SHA richiede una nuova verifica; una head che cambia durante il controllo produce `uncertain` e non viene marcata passed.
- Il PAT iniziale è fine-grained, repository-scoped e privo di Contents write: Contents read, Pull requests read, Issues write, Metadata read. Il token è disponibile solo al client API/publisher ristretto, mai a Goose o ai processi di test/build.
- Non si eseguono task code, non si modifica il branch della PR, non si fa push a main, merge o deploy. Goose resta facoltativo e gate-closed.

La specifica completa e le fasi di accettazione sono in [TAB ChatGPT → GitHub → Termux execution loop](../docs/archive/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md). Il supporto software per questo modello è ancora da implementare: non inferire che il vecchio `poll-once` interroghi PR label o che il publisher V1 sia già compatibile.
