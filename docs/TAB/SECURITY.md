# TAB — modello di sicurezza e autorizzazioni

**Stato della scheda:** corrente al 17 dicembre 2026. Le proposte non implementate sono indicate separatamente.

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

Il comando approved smoke è un percorso distinto: il token publisher viene caricato dopo l'esecuzione dei byte approvati. Questo evita di passarlo al processo figlio, ma comporta che l'operazione possa essere stata eseguita senza riuscire a pubblicare una receipt se il token manca o non è leggibile. Il processo figlio dello smoke riceve un ambiente minimo e non riceve token. Nel branch di review #174, dopo il preflight vengono azzerati i riferimenti principali al read token, ma l'oggetto `read_publisher` conserva ancora il riferimento al token nel processo genitore: è un hardening residuo da correggere o accettare esplicitamente.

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