# TAB — modello di sicurezza e autorizzazioni

**Stato:** CANONICO

**Stato della scheda:** aggiornata al 30 dicembre 2026. Le proposte non implementate sono indicate separatamente.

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

### Acquisizione manuale di sorgenti esterni

La capability tab.source.acquire.v1 è integrata in main (PR #327) ed è limitata a un target Mercury Agent v1.5.7 fissato localmente per repository ID, tag object, commit e tree SHA. Non accetta URL o ref remoti arbitrari; richiede TTY e conferma esatta; verifica repository ID e stato pubblico con un singolo API GET anonimo senza proxy/redirect, usa il Git trusted già configurato e disabilita redirect; applica limiti a pack, file, path, tree, CPU, timeout e spazio libero; rifiuta symlink/submodule, verifica lo SHA-1 Git di ogni blob e crea soltanto file privati non eseguibili. L'acquisizione è stata VERIFICATA su Termux il 28 dicembre 2026: 2.694 file regolari, 63.278.030 byte, zero symlink e zero file con bit eseguibile; manifest, pin e permessi privati sono stati controllati. Il tag upstream è unsigned: il pin SHA locale non è una firma dell'autore. La capability è manual-local-only, non grantable e non-dispatchable; non legge credenziali, non esegue codice e non installa/attiva servizi. L'acquisizione resta nello stesso UID Termux e non costituisce sandbox OS. La staging claim interrotta blocca ogni replay automatico. La sorgente è acquisita, ma Mercury non è installato, configurato o avviato. La nuova capability tab.source.inspect.v1 consente un controllo locale read-only di manifest, pin, tree, permessi e blob già acquisiti; non usa rete, non scrive, non richiede grant e resta non-dispatchable.

## Gate correnti

- `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False`.
- `GOOSE_INVOCATION_GATE_PASSED = False`.
- `GOOSE_EXECUTION_GATE_PASSED = False`.

Il comando approved smoke è un'eccezione fissa, manuale e limitata ai byte con blob SHA approvato. Non apre i gate generali. Nessun polling, webhook, dispatch generale, esecuzione di codice PR arbitrario o Goose automatico è attivo.

## Credenziali e pubblicazione

Il percorso PR verifier legacy separa il PAT read/fetch dal PAT publisher. Il read token serve soltanto a intake e fetch; i riferimenti in memoria vengono rilasciati prima dei controlli/esecuzione, senza garanzia di zeroizzazione fisica. Il publisher PAT è letto soltanto nei percorsi di pubblicazione esplicita, mai passato ai processi figli.

Il comando approved smoke resta un'eccezione fixed-byte, manuale e separata: preflighta entrambi i token, esegue soltanto il blob approvato e pubblica la receipt con read-back; il suo publisher storico può rimuovere `tab:ready`. Questa capacità non è il publisher receipt-only del PR-cluster.

Nel percorso PR-cluster V1-A, l'audit è foreground e one-shot, con PR/base/head fissati, workspace privata detached, auditor trusted e grant locale monouso con preview e conferma TTY. La modalità anonima non legge un PAT; la modalità autenticata confina il token READ al fetch trusted. V1-B è un publisher receipt-only separato, opt-in e default-disabled, protetto da un grant locale distinto: una sola POST del commento receipt seguita da read-back GET-only bounded, senza operazioni sulle label. I grant one-shot e le autorizzazioni publisher usati nelle prove precedenti sono consumati; al momento non è autorizzato alcun ulteriore uso del PAT.

Il PAT publisher richiede GitHub `Issues: write`, che è un permesso repository-wide e non endpoint-scoped. L'allowlist è una mitigazione applicativa, non una riduzione del privilegio GitHub né un confine crittografico. Il preflight verifica file, formato e permessi locali, non i permessi API effettivi.

Il lock e il marker persistente sono locali al medesimo HOME; il marker sopravvive a errori/crash e richiede riconciliazione manuale. Non costituiscono un lock distribuito. La sequenza GET→POST conserva una race residua; non invocare la stessa revisione da dispositivi diversi.

## Diagnostica bounded dei rifiuti API del publisher

Il publisher non espone le risposte HTTP grezze. La diagnostica dei rifiuti API è limitata a: metodo HTTP e nome logico dell'endpoint (`pull-request`, `issue-comments`, `issue-labels`), codice HTTP, request ID GitHub validato se presente, e campo JSON `message` normalizzato e limitato a 240 caratteri. PAT e stringhe che vi assomigliano sono redatti. Non vengono riportati URL o path grezzi, header, body arbitrari o altri campi della risposta; se il body non è JSON valido o non contiene un messaggio, resta un fallback generico. Gli errori di rete e di timeout hanno messaggio generico.

Un esito incerto non dimostra che la richiesta non abbia avuto effetto. Dopo una DELETE di label con risposta ambigua, eseguire una lettura separata dello stato remoto e riconciliare il read-back prima di ogni nuova azione: non ripetere POST/DELETE alla cieca. Conservare request ID e stato locale per la diagnosi; per un 403, distinguere il permesso effettivo richiesto tramite metodo, endpoint logico e messaggio prima di qualunque nuovo tentativo.

## Evidenze operative documentabili

Le verifiche post-rotazione hanno confermato il percorso READ (coda PR e Contents API) e il percorso di pubblicazione PUBLISHER tramite receipt B2 sulla PR #209, con read-back esatto della receipt. La cronologia eventi GitHub registra la rimozione di `tab:ready` dopo la pubblicazione; questo riscontro sugli eventi non va descritto come GET indipendente dello stato della label. La receipt conferma che il processo figlio non ha ricevuto credenziali.

Le credenziali operative sono gestite dal proprietario fuori dal repository. Questa documentazione descrive separazione, privilegi e capacità verificate, non inventari, stato, scadenze o revoca di singoli token. Le verifiche non certificano ogni possibile scope/API, non aprono il gate generale e non autorizzano polling, dispatch, codice PR arbitrario o Goose.

## Proposta di autorizzazione globale e cluster — non implementata

Il proprietario ha concordato in discussione un modello futuro con:
- attivazione globale manuale sul telefono, default `DISABLED`;
- durata iniziale proposta di 20 minuti, senza rinnovo automatico;
- autorizzazione per un cluster dichiarativo di operation ID e parametri tipizzati;
- cluster vincolato a una sola PR, repository, base SHA e head SHA;
- scadenza al completamento del cluster o al limite temporale, revoca locale e comportamento fail-closed.

Questa è una proposta di attivazione globale, non una capability implementata. Il grant locale persistente monouso del cluster audit-only è invece IMPLEMENTATO: usa ledger SQLite locale, identità di sessione HOME, TTL limitato da policy, preview canonica, conferma TTY esplicita, claim atomico e recovery fail-closed; non è un'autorizzazione remota. Il publisher receipt-only usa un grant distinto. PR #359 aggiunge un facade dispatcher locale foreground con handler statici per V1-A e V1-B; non crea grant, non esegue codice PR e non rende dispatchable le operation ID. Restano non implementati l'arming globale del telefono, un nonce fuori banda, un timer globale e il dispatcher generale/polling persistente. La presenza del ledger locale non equivale quindi all'attivazione del dispatch remoto.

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

La stessa scansione dichiara un riscontro distinto nei **metadati Git**: 5–6 commit storici, presenti su circa 210 branch e riferimenti PR ma non in `main`, contengono un indirizzo email personale come autore/committer. Nessun indirizzo viene riprodotto qui. Un nuovo commit non elimina i metadati storici; non sono state autorizzate riscritture della cronologia, cancellazioni di branch o richieste a GitHub Support. Il dettaglio dichiarato è registrato nella PR [#178](https://github.com/FrancescoCognome/termoose/pull/178).

Questa evidenza va letta con il suo perimetro: assenza di segreti nei blob analizzati non equivale ad assenza di dati personali nei metadati Git, né a certificazione indipendente dell'intera cronologia.
