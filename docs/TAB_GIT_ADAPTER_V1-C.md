# TAB V1-C — Git adapter

**Stato:** trasporto Git implementato in PR draft #45; non installato né eseguito su Termux. I comandi legacy `claim` e `publish` sono disabilitati: il primo non applicava la policy locale/lifecycle V1-E+, il secondo non consumava il preflight V1-N.

## Funzioni

- Fetch del branch task configurato e lettura dei file JSON in `coordination/inbox/`.
- Validazione UTF-8 strict, limite 64 KiB, chiavi duplicate, schema v1, path, nome file e stato `pending`.
- Claim remoto con ref `refs/heads/tab/claims/<task_id>`, creato con empty force-with-lease: il server deve confermare atomicamente che il ref non esiste già; verificato rileggendo il remote.
- `prepare_task` risolve e materializza la workspace snapshot prima di creare il claim remoto; tree non supportati, path non sicuri e limiti locali falliscono senza lasciare un claim orfano. Un eventuale errore successivo al claim resta invece soggetto a recovery supervisionato.
- V1-Z vincola la preparazione e il claim al commit Git e al digest SHA-256 esatti osservati durante l'intake. Il trasporto rifiuta anche un re-commit dello stesso JSON sotto un nuovo commit, prima della mutazione remota.
- Primitive di basso livello per push limitato a branch `agent/goose/TAB-...`; non costituiscono un publisher autorizzato e non devono essere invocate direttamente.
- Il provider GitHub CLI per PR draft esiste come primitiva di basso livello, ma non è esposto dal percorso operativo: il publisher legacy è disabilitato fino all'integrazione col gate V1-N.
- Test con repository bare locale sintetico, senza rete o credenziali.

## Prerequisiti locali (non ancora da eseguire)

- Checkout Git dedicato al worker, con remote `origin` configurato senza credenziali incorporate nell'URL.
- Autenticazione Git tramite SSH agent o Git credential helper.
- GitHub CLI `gh` autenticata localmente per l'apertura delle PR.
- Python 3.10+ e Git disponibili.

TAB non configura né legge credenziali, non installa strumenti e non modifica il checkout dell'utente durante questa tranche.

## Comandi

```bash
python -m coordination.worker.git_cli --repo /percorso/checkout list
```

`list` resta una lettura esplicita, non un demone di polling. I comandi legacy `claim` e `publish` sono riconosciuti ma disabilitati e restituiscono exit code 2 prima di aprire il checkout o contattare GitHub. Per acquisire un task usare esclusivamente `orchestrator_cli prepare` o il pipeline one-shot `orchestrator_cli run TASK_ID`, sempre con policy locale indipendente. V1-Z collega intake, prepare/claim, controlli statici e publication preflight, ma V1-N/V1-Z producono soltanto un piano non mutante; non esiste attualmente un publisher operativo.

## Sicurezza e limiti

- I comandi Git sono invocati con argv, mai tramite shell.
- Prompt interattivi Git disabilitati; timeout e output diagnostico minimizzati.
- URL HTTPS con username/password incorporati rifiutati.
- Task remoti non sono autorizzazioni; ogni task invalido blocca l'intero intake.
- Claim esistenti o ambigui bloccano il task; nessun takeover automatico.
- Il vecchio comando CLI `git_cli claim` non è un percorso autorizzato: è disabilitato perché non applicava la policy locale né persisteva il lifecycle supervisionato.
- Il claim è un ref immutabile, non una lease: claim orfani richiedono recovery supervisionato.
- Nessun polling continuo, invocazione Goose, merge, auto-merge, push a `main`, deploy o modifica runtime.
- GitHub CLI è il provider PR iniziale; un adapter futuro può supportare Gitea/Forgejo senza cambiare il protocollo Git.

## Test

```bash
python -m unittest discover -s tests/coordination -p 'test_*.py' -v
```

I test del trasporto usano remote bare locali temporanei e non necessitano di credenziali reali.


**Nota V1-O:** il comando `git_cli publish` è disabilitato perché la precedente CLI accettava scope passati dal chiamante e poteva effettuare push/creare PR senza consumare il report, il plan digest e la policy locale verificati da V1-N. Una futura integrazione dovrà applicare il gate end-to-end e creare soltanto PR draft.


## Integrità del remote — V1-P

Prima di qualsiasi fetch o push, il trasporto richiede un solo URL di fetch e un solo URL di push, identici dopo la risoluzione Git. Rifiuta quindi `pushurl` separati e configurazioni multi-URL. Il checkout e la sua configurazione Git locale restano trusted input predisposti dall'operatore; questo controllo non è una sandbox né un'allowlist di host.


## Workspace pre-claim cleanup — V1-S

V1-R materializza la snapshot locale prima del claim remoto, così un tree non materializzabile non lascia un claim permanente senza workspace. La review successiva ha rilevato il caso complementare: se il claim viene rifiutato con certezza (ad esempio perché esiste già uno stato locale), la snapshot appena creata non deve restare orfana.

V1-S aggiunge una pulizia vincolata alla receipt: verifica il percorso sotto `.git/tab-workspaces`, ownership e permessi privati, identità del manifest e digest prima di rimuovere snapshot e manifest. Gli errori di `claim_task` precedenti alla mutazione remota attivano la pulizia. Se l'esito del claim è incerto o la persistenza dello stato locale fallisce dopo il claim, gli artefatti vengono conservati per recovery supervisionato.

La pulizia è manutenzione locale, non una barriera contro processi ostili con lo stesso UID. Nessun takeover automatico e nessuna esecuzione Goose.


Il comando `orchestrator_cli claim` claim-only è disabilitato insieme al claim Git CLI legacy: riservava il task senza creare una workspace, e il successivo `prepare` non poteva riprendere uno stato già claimed. Usare `orchestrator_cli prepare` come unico percorso operativo di acquisizione.


## Storia branch e secret-scan — V1-V

La primitiva `push_task_branch` non deve affidarsi soltanto al diff del tree finale: una credenziale introdotta in un commit intermedio e poi rimossa non compare nel diff finale, ma il blob resta raggiungibile dalla storia che verrebbe trasferita.

V1-V richiede che il branch task sia esattamente un singolo commit snapshot il cui unico parent è il base SHA approvato. Branch con commit intermedi, merge o parent differente vengono rifiutati prima di calcolare il diff e prima del push. In questo modo ogni nuovo blob raggiungibile dal branch appartiene al tree finale confrontato con la base e sottoposto al controllo segreti.

Questa è una difesa aggiuntiva della primitiva low-level, non un publisher autorizzato: il comando CLI publish resta disabilitato e il futuro publisher dovrà comunque consumare il report/policy V1-N e ripetere i controlli immediatamente prima della mutazione.


## Esito claim: rifiuto certo vs mutazione incerta — V1-W

Il trasporto distingue ora due errori tipizzati: `ClaimNotCreatedError` per le condizioni che dimostrano che il worker non ha creato un claim remoto (validazione, lock, fetch, digest, task già claimato da un altro worker); `ClaimResultUncertainError` quando un errore avviene dopo l'inizio del push e non è possibile stabilire con certezza l'esito remoto. Il lifecycle pulisce la snapshot pre-claim solo nel primo caso e conserva workspace/manifest nel secondo. Errori adapter non classificati restano conservativi e preservano gli artefatti. Test dedicati coprono entrambi i percorsi.


## Serializzazione delle fetch su FETCH_HEAD — V1-X

`fetch_tasks()` e `fetch_commit()` usano FETCH_HEAD e lo leggono in più comandi Git. Tutte le operazioni TAB che scrivono/leggono FETCH_HEAD condividono ora `.git/tab-worker.lock`; il claim usa lo stesso lock e chiama la variante interna non-locking per evitare deadlock. Le fetch concorrenti che trovano il lock falliscono prima della rete. Il vecchio lock path sotto la directory di stato viene rifiutato dal claim se ancora presente, per richiedere recovery esplicito invece di ignorare un lock storico. Questo serializza le operazioni TAB nello stesso checkout; non coordina processi Git esterni che ignorino il lock, quindi il checkout deve restare dedicato al worker.


## Pipeline one-shot — V1-Z

`orchestrator_cli run TASK_ID` è un comando esplicito, non un servizio di polling. Se il task è bloccato non crea claim; se è ammesso, prepara workspace e claim vincolati a commit/digest, esegue soltanto controlli statici trusted e rifà il fetch prima del preflight. Non esegue codice del task, non invoca Goose, non crea commit, non fa push e non apre PR. Il claim remoto resta una mutazione supervisionata. Specifica: `TAB_ORCHESTRATOR_V1Z.md`.
