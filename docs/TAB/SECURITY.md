# TAB — modello di sicurezza e autorizzazioni

**Stato della scheda:** corrente al 18 dicembre 2026. Le proposte non implementate sono indicate separatamente.

## Principi di fiducia

1. GitHub è un piano di coordinamento e tracciabilità, non un'autorità locale.
2. Task, PR, commenti, label e file remoti sono input non attendibili. Una frase che dichiara un'approvazione non apre un gate sul dispositivo.
3. Il dispatcher, le capability e la policy sono locali e trusted.
4. Le richieste remote possono indicare soltanto operation ID ammessi e parametri tipizzati. Non possono fornire shell, argv, script arbitrari o percorsi liberi.
5. Repository, identità, base/head SHA, integrità e scope devono essere verificati prima dell'uso.
6. Esecuzione, audit, pubblicazione e deployment sono capacità distinte, con autorizzazioni distinte.
7. I processi ricevono soltanto le credenziali strettamente necessarie. I token non vanno riportati in chat, repository, log o report.

## Confine effettivo

Worktree, directory temporanee, Python `-I`, ambienti ridotti, timeout e limiti output sono controlli applicativi. Non sono sandbox OS.

I processi eseguiti sotto lo stesso UID dell'app Termux possono conservare accesso alle risorse consentite a quell'UID. Non è dimostrato un confine OS che isoli filesystem, processi e rete; non è dimostrato un egress firewall generale. La CI Linux non certifica questi aspetti su Android/Termux.

## Gate correnti

- `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False`.
- `GOOSE_INVOCATION_GATE_PASSED = False`.
- `GOOSE_EXECUTION_GATE_PASSED = False`.

Il comando approved smoke è un'eccezione fissa, manuale e limitata ai byte con blob SHA approvato. Non apre i gate generali. Nessun polling, webhook, dispatch generale, esecuzione di codice PR arbitrario o Goose automatico è attivo.

## Credenziali e pubblicazione

Il percorso PR verifier separa il PAT read/fetch dal PAT publisher. Il read token è usato per intake/fetch e viene rimosso dal riferimento del client prima dei controlli. Il publisher token è letto soltanto quando la pubblicazione è richiesta.

La baseline integrata in `main` (PR #172) carica il publisher token dopo l'esecuzione dei byte approvati: se il token manca o non è leggibile, lo smoke può essere stato eseguito senza una receipt. La PR draft #181 consolida il preflight proposto in #174 con il cleanup post-receipt di #179: entrambi i token vengono letti e validati prima della worktree e dello smoke; il riferimento `read_publisher.token` viene azzerato prima della preparazione, mentre `manager.fetch_token`, `client.token` e il riferimento locale al read token vengono azzerati dopo il fetch e prima dell'esecuzione. Il publisher PAT non viene passato al processo figlio. La CI Linux/offline sulla head `c67454b7f0f55148d83bd586bbd2cfc8027ee862` è SUCCESS ([run #50357114127](https://github.com/FrancescoCognome/termoose/actions/runs/50357114127), router 111/111, TAB 510/510), ma non costituisce una nuova prova Termux. La head corrente restringe inoltre il publisher con un'allowlist locale e usa read-back esatto delle receipt smoke/report dopo POST riusciti o ambigui; la riconciliazione delle label è condivisa e fail-closed. GLM ha revisionato la precedente head `a67ad8c74e`; i finding F1–F5 sono stati affrontati sulla head corrente con regressioni. Codex ha revisionato la head corrente senza rilevare problemi maggiori; la security review separata resta pendente. La DELETE ambigua del publisher report è stata ricondotta al medesimo percorso fail-closed dello smoke. Il preflight verifica che il publisher token sia leggibile e formalmente valido, non dimostra che disponga del permesso GitHub `issues:write`.

Il lock esclusivo e il marker persistente di #181 coordinano soltanto processi che condividono lo stesso HOME e bloccano retry automatici dopo un tentativo riservato. Ogni directory creata è resa durevole sincronizzando il parent; marker e directory finale sono sincronizzati prima dell'esecuzione. Non sono un lock distribuito. Dopo una DELETE o una verifica post-DELETE con esito ambiguo il publisher rilegge la PR e riconcilia la label; anche un POST di riaccodamento con risposta persa viene verificato con un nuovo read-back; il riaccodamento dopo un head race usa ancora la sequenza GET→POST non atomica e conserva una race residua. Non invocare la stessa revisione PR da dispositivi diversi.

Prima di rendere ricorrente il ciclo va pianificata la rotazione dei PAT e verificato che ciascuna credenziale abbia soltanto i permessi necessari. Non riportare mai valori o contenuti dei token.

## Proposta di autorizzazione globale e cluster — non implementata

Il proprietario ha concordato in discussione un modello futuro con:
- attivazione globale manuale sul telefono, default `DISABLED`;
- durata iniziale proposta di 20 minuti, senza rinnovo automatico;
- autorizzazione per un cluster dichiarativo di operation ID e parametri tipizzati;
- cluster vincolato a una sola PR, repository, base SHA e head SHA;
- scadenza al completamento del cluster o al limite temporale, revoca locale e comportamento fail-closed.

Questa è una proposta concordata come direzione, non una specifica finale né una capability implementata. I revisori hanno chiesto di definire prima le operazioni concrete del primo cluster. Non esistono ancora arming, grant persistente, nonce fuori banda, timer o consumo atomico implementati.

Webhook, Worker/relay Cloudflare, Durable Object, polling persistente e trasporto persistente sono rinviati. Il primo passo deve restare manuale; il relay non può diventare una fonte di autorizzazione del dispositivo.

## Condizioni prima di ampliare l'esecuzione

- Definire esattamente l'operazione e i parametri ammessi.
- Verificare che il contenuto eseguito sia quello approvato e pin-nato.
- Dimostrare isolamento OS ed egress adeguati oppure mantenere il sistema Git-only/read-only.
- Separare credenziali di lettura, esecuzione e pubblicazione.
- Registrare l'intento prima di ogni operazione monouso; in caso di crash o esito incerto non effettuare retry automatici.
- Ottenere autorizzazione esplicita per ogni modifica al dispositivo o apertura di gate.

## Audit privacy del repository — 18 dicembre 2026

**DICHIARATO da Claude, non certificato autonomamente dalla CI:** la scansione del clone completo avrebbe coperto 339 riferimenti (branch, tag e `refs/pull/*`), 2.982 commit e 3.083 blob unici, includendo il GZIP decompresso. Il report non rileva PAT GitHub, chiavi API, JWT, materiale di chiave privata, URL con credenziali, IP privati o email personali nei contenuti dei file; le assegnazioni e gli URL sospetti identificati sono attribuiti a codice e fixture sintetiche. Il GZIP è dichiarato ispezionato e pulito.

La stessa scansione dichiara un riscontro distinto nei **metadati Git**: 5–6 commit storici, presenti su circa 210 branch e riferimenti PR ma non in `main`, contengono un indirizzo email personale come autore/committer. Nessun indirizzo viene riprodotto qui. Un nuovo commit non elimina i metadati storici; non sono state autorizzate riscritture della cronologia, cancellazioni di branch o richieste a GitHub Support. Il dettaglio dichiarato è registrato nella PR [#178](https://github.com/FrancescoCognome/termoose/pull/178) e nel documento storico `docs/TAB_GOOSE_SECURITY_GATE.md`.

Questa evidenza va letta con il suo perimetro: assenza di segreti nei blob analizzati non equivale ad assenza di dati personali nei metadati Git, né a certificazione indipendente dell'intera cronologia.
