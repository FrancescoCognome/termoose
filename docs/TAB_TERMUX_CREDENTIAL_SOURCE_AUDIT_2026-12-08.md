# TAB — audit sorgente credenziale Kai Router su Termux

**Data:** 8 dicembre 2026  
**Ambito:** preflight non mutante sul Termux principale, relativo alla preparazione dello smoke provider-backed della PR #130.  
**Provenienza:** output dei comandi eseguiti dall'utente e riportati in chat; non è una sessione runtime osservata direttamente dal repository.

## Esito sintetico

**[DICHIARATO - DATA]** Il comando `kai` è un alias Zsh che punta a `~/kai-ecosystem/scripts/kai.sh`. Durante il controllo è stato osservato un processo Python il cui argomento script era `router.py`, coerente con il Kai Router storico. La sorgente della credenziale upstream necessaria allo smoke PR #130 non è stata ancora verificata.

Lo smoke provider-backed **non è stato invocato**. Il preflight iniziale ha rilevato `KAI_ROUTER_KEY` assente nella shell che eseguiva il controllo. Un precedente tentativo di leggere l'ambiente di un PID router è stato negato da Android; quel PID era poi scomparso. Non è stato verificato l'ambiente del successivo PID 9656.

## Evidenze riportate

| Controllo | Risultato osservato | Interpretazione limitata |
|---|---|---|
| `whence -w kai` | `kai: alias` | `kai` è un alias Zsh, non un eseguibile individuato da `whence -p`. |
| Espansione del primo comando dell'alias | `/data/data/com.termux/files/home/kai-ecosystem/scripts/kai.sh` | Target dell'alias identificato. |
| `kai.sh` | Eseguibile, 11 righe; ultima modifica riportata 19 novembre 2026 | Il controllo statico limitato non ha trovato i pattern cercati per `KAI_ROUTER_KEY`, caricamento env/config, background o `router.py`. Questo non dimostra che lo script non richiami indirettamente altri componenti. |
| Processo PID 20423 | Non presente al controllo successivo | Il PID router precedentemente osservato era terminato; non va riutilizzato come evidenza di processo attivo. |
| Processo PID 9656 | `python3`, PPID 1, cwd HOME, eseguibile Python 3.14; due argomenti, uno identificato come `router.py`; UID 11243 | Evidenza compatibile con il router storico avviato in background. È uno snapshot temporale, non una garanzia che il processo sia tuttora attivo. |
| Static scan di `router.py` | Riferimento a `KAI_ROUTER_KEY` alla riga 367; riferimenti ai pattern di ambiente/configurazione alle righe 23, 68, 72, 75, 86, 94 e 367 | La scansione ha stampato solo numeri di riga e categorie, non il codice né valori. Non determina da sola quale file o provider alimenti la variabile. |
| Shell corrente | `KAI_ROUTER_KEY` assente | Il comando smoke lanciato direttamente da quella shell non riceverebbe la variabile da quell'ambiente. |
| Ambiente processo router | Un precedente tentativo su PID 20423 è risultato non leggibile per permessi Android | Non equivale a credenziale assente. Non è stata letta la variabile del successivo PID 9656. |
| Backend locale | L'utente ha successivamente riportato HTTP 200 su 8087 e 8097 e una richiesta LFM2.5 completata via proxy 8087 | Il backend chat è risultato raggiungibile in quel controllo successivo. Questo non prova la disponibilità della credenziale per il processo smoke. |

## Verifica del codice PR #130

Nel branch `feat/tab-provider-backed-smoke-20261207`, `coordination/worker/provider_smoke.py` costruisce il callback trusted in `main()` usando `environ = os.environ`; il callback chiama `_required_auth_token(environ)`. Quindi la credenziale viene cercata nell'ambiente **del processo che avvia il comando smoke**.

Il comando crea una RouterApplication temporanea e non si collega al processo storico `~/kai-ecosystem/scripts/router.py` già in esecuzione. La presenza della credenziale nell'ambiente del router storico non la trasferisce automaticamente alla shell o al processo smoke. La documentazione e la descrizione della PR devono riflettere questo limite.

Il profilo Goose dello smoke #130 disabilita le estensioni e non espone strumenti. Non avvia il server MCP workspace: MCP è parte dell'integrazione task #129, ma non di questa prova provider-only.

## Cosa non è stato fatto

- Nessun valore di credenziale è stato letto, stampato, copiato o richiesto all'utente.
- Nessun file segreto o configurazione personale è stato aperto o modificato.
- Nessun processo router o backend è stato avviato, arrestato o riavviato per questi controlli.
- Nessuna invocazione Goose è avvenuta; l'autorizzazione one-shot provider-backed resta inutilizzata.
- Nessun task TAB, inbox Git, claim, workspace, pubblicazione, merge o deployment è stato eseguito.
- Nessuna modifica runtime Termux/Android è stata effettuata.

## Passi successivi

1. Identificare in modo non divulgativo come `router.py` ottiene la credenziale, distinguendo la fonte effettiva da semplici nomi di variabili o percorsi storici.
2. Progettare un launcher fidato che possa recuperare la credenziale dalla fonte esistente e passarla direttamente in memoria al broker, senza inserirla in argv, file o ambiente Goose. Non chiedere all'utente di esportarla o incollarla.
3. Aggiornare e testare il codice repository-side prima di qualsiasi invocazione.
4. Ripetere soltanto controlli non mutanti finché il meccanismo non è verificato. Lo smoke resta un solo tentativo: se Goose viene invocato e il test fallisce, nessun retry senza nuova autorizzazione.

## Rischi e limiti residui

L'esecuzione resta nello stesso UID Termux. Il token di sessione del broker non costituisce una sandbox OS; le stringhe Python non garantiscono zeroizzazione sicura della memoria. L'accettazione del rischio same-UID non autorizza task reali né ulteriori invocazioni Goose.

## Follow-up static scan of launcher chain — 8 dicembre 2026

L'utente ha riportato un ulteriore controllo locale, limitato a nomi e metadati:

- `kai.sh` richiama script denominati `router-start.sh` e `goose-auto.sh` (quest'ultimo compare due volte nell'output).
- L'analisi AST di `router.py` non ha rilevato chiamate a `load_dotenv` o `dotenv_values`.
- La stringa letterale `KAI_ROUTER_KEY` è stata individuata alla riga 367.

Queste evidenze restringono la catena da ispezionare, ma non dimostrano ancora dove venga caricata la credenziale: il caricamento potrebbe avvenire in `router-start.sh`, in un altro componente o prima dell'avvio del processo. L'output non mostra i contenuti degli script né valori segreti. Non è stato letto alcun segreto e non è stata effettuata alcuna modifica runtime.

**Follow-up static scan of intermediate launchers — 8 dicembre 2026**

L'utente ha riportato un controllo statico che non stampa righe sorgente né valori:

| Script | Righe | Variabili rilevate | Script richiamati | File config rilevati | Meccanismi rilevati |
|---|---:|---|---|---|---|
| `router-start.sh` | 18 | `AUTH_FILE`, `HOME`, `KAI_CLOUD`, `KAI_ROUTER_KEY` | `router.py` | `auth.env` | Nessuno tra i pattern testati (`source`, `export`, `dotenv`, `keyring`, `secret`) |
| `goose-auto.sh` | 16 | `AUTH_FILE`, `GOOSE_CONTEXT_STRATEGY`, `GOOSE_ENABLE_ROUTER`, `GOOSE_MODE`, `GOOSE_MODEL`, `GOOSE_PROVIDER`, `HOME`, `KAI_ROUTER_KEY`, `XDG_CONFIG_HOME` | Nessuno rilevato | `auth.env` | Nessuno tra i pattern testati (`source`, `export`, `dotenv`, `keyring`, `secret`) |

L'evidenza indica che entrambi gli script fanno riferimento al basename `auth.env` attraverso la variabile `AUTH_FILE`, e menzionano `KAI_ROUTER_KEY`. `router-start.sh` richiama `router.py`; il controllo non ha rilevato altri script richiamati. Tuttavia, l'assenza dei pattern testati non esclude l'uso della sintassi POSIX `.` per includere un file, assegnazioni indirette, espansioni o altri meccanismi. Non sono stati verificati il percorso risolto di `AUTH_FILE`, il contenuto del file, il momento del caricamento o il valore della variabile. Pertanto `auth.env` è una **sorgente candidata**, non una sorgente confermata.

**Passo diagnostico successivo:** eseguire un'ulteriore scansione statica che classifichi soltanto la presenza di sintassi di inclusione shell (sia `source` sia `.`), assegnazioni, export, espansioni indirette e riferimenti a `AUTH_FILE`; restituire esclusivamente categorie booleane e basename, senza righe, valori o contenuti. La sorgente effettiva resta non verificata e lo smoke PR #130 resta non invocato.



## Follow-up boolean scan of shell inclusion syntax — 8 dicembre 2026

L'utente ha riportato un controllo booleano aggiuntivo sui due launcher intermedi. Nessuna riga sorgente, valore o contenuto di configurazione è stato stampato.

| Indicatore | `router-start.sh` | `goose-auto.sh` |
|---|---:|---:|
| File presente | sì | sì |
| Comando `source` | no | no |
| Inclusione tramite `.` | sì | sì |
| Assegnazione di `AUTH_FILE` | sì | sì |
| Espansione di `AUTH_FILE` | sì | sì |
| Riferimento a `auth.env` | sì | sì |
| Assegnazione diretta di `KAI_ROUTER_KEY` | no | no |
| Espansione di `KAI_ROUTER_KEY` | sì | sì |
| Export diretto della chiave | no | no |
| `set -a` / allexport | no | no |
| `eval` | no | no |
| Command substitution | no | no |
| Espansione indiretta | no | no |

Questa evidenza conferma che entrambi gli script includono un file indicato da `AUTH_FILE` tramite la sintassi shell POSIX `.`, e successivamente espandono `KAI_ROUTER_KEY`. I launcher non assegnano direttamente la chiave e non la esportano direttamente secondo i pattern controllati. Il file incluso è identificato dal basename `auth.env`.

**Interpretazione:** `auth.env` è ora il candidato immediato per la definizione o l'export della variabile, ma non è ancora confermato che contenga la credenziale upstream usata dal router. Non sono noti il percorso risolto, il formato del file, l'eventuale presenza di una definizione della chiave o la distinzione tra chiave locale e credenziale upstream. Il file non è stato aperto né il suo contenuto letto.

**Prossimo controllo non divulgativo:** verificare soltanto se il file `auth.env` esiste al percorso risolto da `AUTH_FILE`, e restituire indicatori booleani per le forme di assegnazione/export della variabile `KAI_ROUTER_KEY` (incluse eventuali righe `export KEY=...` e `KEY=...`), senza stampare righe, valori, lunghezze, hash o altri contenuti. Verificare anche se lo stesso nome di variabile compare in più file di configurazione, limitandosi ai basename. Non leggere né mostrare segreti.

Lo smoke PR #130 resta non invocato; l'autorizzazione one-shot non è consumata.


## Follow-up boolean scan of auth.env — 8 dicembre 2026

L'utente ha riportato un controllo statico non divulgativo sul percorso risolto da `AUTH_FILE` nei due launcher:

- entrambi i launcher presentano una singola assegnazione `AUTH_FILE`;
- il percorso risolto identifica un unico file `auth.env`;
- il file esiste, è regolare e leggibile per la scansione statica;
- il file contiene una sola riga;
- il pattern di assegnazione semplice `KAI_ROUTER_KEY=...` non è stato rilevato;
- è stato rilevato il pattern `export KAI_ROUTER_KEY=...`;
- è stato rilevato il nome `KAI_ROUTER_KEY` nel file.

**Conclusione supportata:** `auth.env` esporta `KAI_ROUTER_KEY` con un'assegnazione sulla stessa istruzione `export`. Questo identifica il punto in cui la variabile viene introdotta nell'ambiente dei launcher. Non identifica la provenienza del valore RHS: non sappiamo se sia un literal, un'espansione di un'altra variabile o il risultato di un'espressione/comando. Il contenuto della riga, il valore, la lunghezza, l'hash e qualsiasi segreto non sono stati letti o divulgati.

**Controllo successivo proposto:** una scansione locale che analizzi soltanto la forma sintattica del RHS, restituendo una categoria tra literal, semplice espansione di variabile, command substitution, concatenazione/mista o non classificabile. Deve inoltre rilevare se l'espressione fa riferimento a un altro nome di variabile, restituendo soltanto il nome della variabile (non il suo valore). Non stampare la riga, il RHS, stringhe letterali, lunghezze o hash. Non seguire la catena aprendo altri file di segreti. Se la sorgente è una variabile già presente nell'ambiente del processo, sarà necessario progettare un launcher fidato che recuperi la credenziale dal provider autorizzato in memoria; non si deve leggere l'ambiente del router con metodi privilegiati né copiare la credenziale su disco o nella CLI di Goose.

Lo smoke PR #130 resta sospeso e non invocato; l'autorizzazione one-shot non è consumata.


## Launcher-resolved auth.env confirmation — 8 dicembre 2026

Un successivo controllo statico ha risolto `AUTH_FILE` separatamente per `router-start.sh` e `goose-auto.sh`, senza stampare i percorsi completi o il contenuto dei file. Per entrambi i launcher il risultato è:

- una sola assegnazione `AUTH_FILE`;
- basename del candidato: `auth.env`;
- file esistente e regolare;
- una riga;
- pattern `export KAI_ROUTER_KEY=...` presente;
- riferimento al nome `KAI_ROUTER_KEY` presente.

Questo conferma che entrambi i launcher risolvono un file `auth.env` che esporta `KAI_ROUTER_KEY`. Un controllo precedente sul percorso ipotizzato `~/kai-ecosystem/scripts/auth.env` aveva restituito `auth_file_present: False`; il controllo più recente basato sulla risoluzione di `AUTH_FILE` ha invece trovato il candidato per entrambi i launcher. Non assumiamo che il percorso ipotizzato in precedenza coincida con quello effettivo: il dato affidabile è il risultato della risoluzione eseguita dai launcher.

La provenienza e la semantica del valore RHS restano non determinate. Non è stato letto, stampato, hashato o passato ad altri processi. Non si può concludere che sia la credenziale upstream Kai Router, né che sia una chiave locale. Prima dello smoke è ancora necessario identificare in modo non divulgativo la categoria sintattica del RHS e il suo eventuale riferimento a un'altra variabile, senza eseguire configurazioni o seguire file di segreti.

Lo smoke provider-backed resta non invocato; l'autorizzazione one-shot rimane inutilizzata.


## Rerun after correcting AUTH_FILE path expansion handling — 8 dicembre 2026

Il controllo corretto, che espande staticamente `$HOME` e `${HOME}` senza eseguire i launcher, ha confermato nuovamente per entrambi `router-start.sh` e `goose-auto.sh`:

- una assegnazione `AUTH_FILE`;
- basename `auth.env`;
- file esistente e regolare;
- una riga;
- pattern di export `KAI_ROUTER_KEY` presente.

Il precedente risultato `auth_file_unresolved` era un falso negativo introdotto dal diagnostico, che rifiutava ogni carattere `$` senza distinguere le normali espansioni di HOME. Non costituisce un errore dei launcher. Il percorso effettivo è stato risolto dal controllo aggiornato, ma non viene riportato qui.

Resta da classificare il RHS dell'assegnazione senza divulgarlo. Il prossimo controllo dovrà distinguere espansione parametrica, valore letterale, command substitution e forma mista; non deve valutare l'espressione, seguire file inclusi, interrogare l'ambiente di processi esistenti o stampare contenuti/valori.


## RHS classification result — 8 dicembre 2026

Il controllo statico non divulgativo eseguito dall'utente sul singolo export in `auth.env` ha restituito:

- una sola assegnazione export;
- categoria `literal_or_shell_expression`;
- nessun riferimento a variabili;
- nessuna autoreferenzialità;
- nessuna sostituzione di comando rilevata;
- nessuna virgoletta non terminata.

Il risultato esclude, per la forma analizzata, una normale espansione parametrica e una command substitution riconosciuta dal controllo. **Non prova che il RHS sia una semplice credenziale letterale**, perché la categoria include anche possibili forme shell non classificate; soprattutto, non determina se il valore sia una chiave locale del router, un placeholder o una credenziale upstream. Il valore effettivo non è stato letto, stampato, hashato o divulgato.

La fonte corrente di `KAI_ROUTER_KEY` è quindi un'assegnazione statica nel file `auth.env` risolto dai launcher. La sua semantica e l'autorità che l'ha generata restano sconosciute. Non riutilizzare automaticamente questo valore come credenziale upstream. Prima di procedere, il codice repo-side deve ottenere la credenziale upstream da una sorgente/provider fidato già autorizzato, senza leggere il valore di `auth.env` per dedurne la semantica e senza passarlo a Goose.

**Stato:** smoke sintetico non invocato; autorizzazione one-shot non consumata.


## Semantica verificata di KAI_ROUTER_KEY nel codice mantenuto — 8 dicembre 2026

L'ispezione del codice repository-side risolve la distinzione tra chiave router locale e credenziale API cloud:

- `apps/router/serve.py` definisce `AUTH_TOKEN_ENV = "KAI_ROUTER_KEY"` e `CLOUD_API_KEY_ENV = "GROQ_API_KEY"` come variabili distinte.
- `_required_auth_token(environ)` legge `KAI_ROUTER_KEY` come token di autenticazione del server HTTP locale e ne valida formato/lunghezza.
- `build_application_from_environment()` richiede sempre `KAI_ROUTER_KEY`; richiede `GROQ_API_KEY` soltanto quando `KAI_CLOUD=1`.
- `coordination/worker/provider_smoke.py` crea la RouterApplication temporanea con `cloud_enabled=False`, inietta il provider di autenticazione locale e usa il backend chat locale.
- `coordination/worker/goose_executor.py` costruisce un ambiente Goose isolato da zero; l'ambiente del processo Goose include il token effimero del broker, non eredita `KAI_ROUTER_KEY`.

**Conclusione:** `KAI_ROUTER_KEY` è la chiave locale di autenticazione del Kai Router, non la credenziale upstream Groq. `GROQ_API_KEY` è separata e non è necessaria per il provider-backed smoke con cloud disabilitato. Il valore di `auth.env` non è stato letto o divulgato; la conclusione deriva dai nomi e dai flussi del codice mantenuto, non dal valore segreto. La classificazione RHS letterale è coerente con questa funzione, ma non è stata usata per dedurne il contenuto.

**Conseguenza operativa:** il callback già implementato in PR #130 è il provider corretto per questa prova: legge `KAI_ROUTER_KEY` dall'ambiente fidato del processo launcher, poi il broker la usa esclusivamente per autenticarsi verso la RouterApplication temporanea loopback. Goose riceve solo il token di sessione del broker. Per il dispositivo resta da assicurare che il processo Python venga avviato con l'ambiente preparato dal file `auth.env` tramite il meccanismo shell già usato dai launcher, senza avviare i launcher che producono side effect non necessari.

Lo smoke resta non invocato fino al completamento del controllo CI e al comando one-shot esplicito.


## One-shot smoke preflight outcome — 8 dicembre 2026

L'utente ha eseguito il comando autorizzato per il provider-backed synthetic Goose smoke. Il comando ha restituito:

`PROVIDER-BACKED GOOSE SMOKE ERROR: GooseExecutionError: local chat backend is not ready; Goose was not invoked`

Questo è un arresto pre-invocazione: il controllo di readiness del backend chat locale non è passato. Il runner ha dichiarato esplicitamente che il binario Goose non è stato invocato. Di conseguenza non è stata inviata alcuna richiesta di completamento, non è stato consumato alcun turno Goose e non è stata eseguita alcuna operazione task. Non classificarlo come errore provider/auth o come fallimento del modello.

**Stato di autorizzazione:** il tentativo dello smoke wrapper è stato effettuato, ma Goose non è stato invocato. Non effettuare un retry automatico. Prima di considerare un nuovo tentativo, verificare separatamente la readiness del solo endpoint chat locale, senza leggere segreti, invocare Goose, riavviare servizi o modificare runtime. La precedente autorizzazione era one-shot; qualsiasi nuova invocazione dello smoke wrapper richiede conferma esplicita dell'utente, anche se il primo arresto è avvenuto prima dell'avvio di Goose.

**Prossimo passo diagnostico:** un controllo read-only dal medesimo ambiente Termux deve verificare la risposta HTTP di readiness/configurata dal runner su loopback `127.0.0.1:8087`, riportando soltanto raggiungibilità, status code e tempo di risposta. Non eseguire richieste di completamento e non stampare header, body, environment o credenziali.


## Termux credential and Goose metadata preflight — 8 dicembre 2026

L'utente ha riportato l'esecuzione di un controllo non-task sul worktree aggiornato alla head della PR #130:

- Il processo ha incluso il file `$HOME/.config/kai-router/auth.env` con la sintassi shell `.`.
- `_required_auth_token(os.environ)` ha completato la validazione della variabile locale `KAI_ROUTER_KEY`; il comando ha stampato soltanto un esito booleano/descrittivo, senza mostrare il valore.
- `preflight_goose_metadata()` sul binario staged `~/goose-official-staging-v1.60.2-retry/payload/goose` è terminato con esito positivo.
- Versione riportata: `1.60.2`.
- Le sonde metadata hanno confermato il supporto a `--no-session` e `--max-turns`.
- Il controllo separato di readiness `http://127.0.0.1:8087/health` ha restituito HTTP 200 in 44,9 ms.

Questi risultati confermano la disponibilità del token di autenticazione locale nell'ambiente del processo di preflight, la compatibilità metadata del binario staged e la readiness HTTP del backend chat in quei controlli. Non dimostrano che il provider abbia già completato una richiesta, né che Goose abbia eseguito un turno `run`.

**Nessuna invocazione `goose run` è stata eseguita.** Non è stato eseguito alcun task, né è stato aperto o modificato un workspace task. Nessun segreto è stato stampato o copiato su disco. Le sonde `--version` e `run --help` sono controlli metadata, non una prova end-to-end del provider.

**Stato:** prerequisiti read-only/metadata superati; smoke provider-backed one-shot ancora in attesa di conferma esplicita prima dell'invocazione. Non eseguire retry o task reali senza nuova autorizzazione.
