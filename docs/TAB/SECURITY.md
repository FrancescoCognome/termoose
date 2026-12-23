# TAB — modello di sicurezza e autorizzazioni

**Stato:** CANONICO

**Stato della scheda:** aggiornata al 23 dicembre 2026. Le proposte non implementate sono indicate separatamente.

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

Il percorso PR verifier separa il PAT read/fetch dal PAT publisher. Il read token serve soltanto a intake e fetch; i riferimenti in memoria vengono azzerati prima dei controlli/esecuzione. Il publisher PAT viene letto soltanto per la pubblicazione esplicita e non è passato ai processi figli.

Il comando approved smoke preflighta entrambi i token prima della worktree. Il publisher applica un'allowlist locale: lettura limitata a PR/commenti, POST di commenti redatti e aggiunta della sola label `tab:ready`, DELETE limitata alla rimozione della stessa label. Receipt e report vengono verificati con read-back esatto; il POST non viene ripetuto automaticamente. La label è rimossa soltanto dopo receipt verificata.

Il PAT publisher richiede GitHub `Issues: write`, che è un permesso repository-wide e non endpoint-scoped. L'allowlist è una mitigazione applicativa, non una riduzione del privilegio GitHub né un confine crittografico. Il preflight verifica file, formato e permessi locali, non i permessi API effettivi.

Il lock e il marker persistente sono locali al medesimo HOME; il marker sopravvive a errori/crash e richiede riconciliazione manuale. Non costituiscono un lock distribuito. La sequenza GET→POST conserva una race residua; non invocare la stessa revisione da dispositivi diversi.

## Diagnostica bounded dei rifiuti API del publisher

Il publisher non espone le risposte HTTP grezze. La diagnostica dei rifiuti API è limitata a: metodo HTTP e nome logico dell'endpoint (`pull-request`, `issue-comments`, `issue-labels`), codice HTTP, request ID GitHub validato se presente, e campo JSON `message` normalizzato e limitato a 240 caratteri. PAT e stringhe che vi assomigliano sono redatti. Non vengono riportati URL o path grezzi, header, body arbitrari o altri campi della risposta; se il body non è JSON valido o non contiene un messaggio, resta un fallback generico. Gli errori di rete e di timeout hanno messaggio generico.

Un esito incerto non dimostra che la richiesta non abbia avuto effetto. Dopo una DELETE di label con risposta ambigua, eseguire una lettura separata dello stato remoto e riconciliare il read-back prima di ogni nuova azione: non ripetere POST/DELETE alla cieca. Conservare request ID e stato locale per la diagnosi; per un 403, distinguere il permesso effettivo richiesto tramite metodo, endpoint logico e messaggio prima di qualunque nuovo tentativo.

## Verifica operativa dei token TAB — 23 dicembre 2026

- **READ:** check strutturale locale PASSED; query GraphQL della coda PR PASSED; lettura API `contents/README.md` alla SHA di `main` PASSED. Il vecchio READ resta conservato come backup locale e non è stato revocato su GitHub.
- **PUBLISHER:** check strutturale locale PASSED; lettura issue e PR PASSED; pubblicazione della receipt B2 sulla PR #209 e read-back esatto PASSED. Questo ha esercitato il permesso `Issues: write` soltanto attraverso l'endpoint/payload allowlisted previsto. Non riduce lo scope repository-wide del PAT.
- La receipt conferma che il processo figlio non ha ricevuto credenziali. Il comando ha riportato la rimozione di `tab:ready`, ma il read-back indipendente della label non è stato disponibile dal connector.
- Queste verifiche non certificano ogni possibile scope/API, non aprono il gate generale e non autorizzano polling, dispatch, codice PR arbitrario o Goose.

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

La stessa scansione dichiara un riscontro distinto nei **metadati Git**: 5–6 commit storici, presenti su circa 210 branch e riferimenti PR ma non in `main`, contengono un indirizzo email personale come autore/committer. Nessun indirizzo viene riprodotto qui. Un nuovo commit non elimina i metadati storici; non sono state autorizzate riscritture della cronologia, cancellazioni di branch o richieste a GitHub Support. Il dettaglio dichiarato è registrato nella PR [#178](https://github.com/FrancescoCognome/termoose/pull/178).

Questa evidenza va letta con il suo perimetro: assenza di segreti nei blob analizzati non equivale ad assenza di dati personali nei metadati Git, né a certificazione indipendente dell'intera cronologia.
