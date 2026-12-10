# TAB secret triage — Termux evidence (10 dicembre 2026)

## Ambito

Verifiche read-only autorizzate sul checkout `~/termoose`, usando il clone separato dell'auditor aggiornato al commit `2d5afc66431623c5525d2ecfc98782c14ec70c3f`.

Nessun valore candidato, segreto, hash/fingerprint o frammento di contenuto sensibile è riportato in questo documento.

## Risultato del triage

- Report ID iniziale: `546b7225f2e74dfb88341cdac070ea75`.
- Data report: `2026-12-10T21:36:08Z`.
- Candidati high-entropy: 134; limite 500 non raggiunto.
- I valori non sono stati inclusi nel report (`values_included=false`).
- Le 134 sequenze ricadono su 96 righe distinte; più sequenze possono appartenere alla stessa riga.
- La classificazione del contesto è euristica e non prova che un candidato sia un segreto o un falso positivo.
- Le categorie osservate includono `ambiguous-context`, `documentation-or-fixture-context` e almeno un candidato `credential-context`.

## Verifiche strutturali aggiuntive

### Workflow GitHub Actions

I candidati alle righe 5 e 7 di `.github/workflows/validate.yml` ricadono nei valori delle proprietà YAML `branches` per gli eventi `push` e `pull_request`. Le righe contengono elenchi estesi di branch/ref; la verifica non ha rilevato riferimenti espliciti a `secrets.*`, `vars.*`, `github.*` o `env.*` nelle righe esaminate. La struttura è coerente con elenchi di branch, quindi questi candidati sono falsi positivi strutturali.

### Manifest — array documentation

La riga 79 di `docs/manifest.json`, associata dal triage alla categoria `credential-context`, appartiene all'array top-level `documentation`. La verifica mirata ha trovato due stringhe di 45 caratteri nell'array; le sequenze candidate misurano rispettivamente 42 caratteri, con entropia 4,40 e 4,13 bit/carattere. Nessuna delle due presenta indicatori di contesto credenziale o indicatori strutturali di URL, Git, hash, branch o configurazione nella stringa esaminata.

La struttura JSON non contiene chiavi con nomi indicativi di secret, token, password, credential, API key o auth. Il candidato segnalato è quindi un probabile falso positivo documentale. Nessuna allowlist è stata creata.

### Manifest — campo notes

La riga 189 corrisponde al campo top-level `notes`, una stringa narrativa di 16.140 caratteri contenente 24 sequenze candidate. La verifica mirata della sequenza 19 ha rilevato:
- lunghezza 47 caratteri ed entropia 4,42 bit/carattere;
- classi miste, con prevalenza di maiuscole, e separatori compatibili con un riferimento a percorso/identificatore;
- due segmenti separati da slash, con lunghezze 4 e 42;
- nessuna forma di URL, SHA-1/SHA-256 esatto, assegnazione di variabile d'ambiente o sintassi `chiave=valore`;
- nessuna parola di credenziale nella frase immediatamente contenente la sequenza; la parola che aveva attivato il contesto credenziale compare soltanto nella finestra testuale più ampia.

La forma è compatibile con un riferimento/identificatore path-like e rende probabile un falso positivo contestuale. Non è però possibile certificare la semantica del riferimento dalla sola forma: il candidato resta **non confermato**, non viene allowlistato e non è dichiarato innocuo.

Le altre 23 sequenze del campo `notes` non sono state tutte sottoposte a revisione semantica individuale; gli indicatori raccolti sono compatibili in larga parte con riferimenti Git, hash, configurazioni ed esempi, ma non costituiscono una chiusura completa del triage.

## Stato dell'audit

L'audit del checkout resta `blocked`:

- inventario filesystem, Git read-only, `git diff --check`, sintassi Python (74 file), sintassi JSON (17 file) e policy path: `passed`;
- secret scan: `blocked` per un file binario non sottoposto alla scansione testuale e `failed` per candidati high-entropy non tutti risolti;
- il file `archive/recovered-2026-11-22/router-last-tested.py.gz` era stato precedentemente decompresso solo in memoria (23.356 byte, entro 1 MiB); la scansione del payload decompresso non aveva prodotto finding. L'auditor ordinario continua correttamente a segnalare che il file compresso non è stato scansionato come testo.

Il checkout aveva HEAD `f037124555822b59598aed84946e3d575c47e35b` e quattro file untracked preesistenti (`--policy`, `--repo`, `--task-ref`, `plan`), preservati. Nessuna modifica al checkout, indice Git, configurazione o dati utente.

## Invarianti

- `execution=not-performed`
- `goose=not-invoked`
- `network=not-used` per le verifiche eseguite su Termux
- `repository_mutations=none` sul checkout Termux

## Decisioni

1. Non sopprimere globalmente la regola high-entropy.
2. Non creare allowlist sulla sola base della classificazione euristica o della forma path-like.
3. Considerare i candidati ambigui e quelli con contesto credenziale non risolti finché non sia possibile una revisione semantica mirata senza esporre i valori.
4. Se un candidato viene confermato come credenziale reale, gestire la revoca/rotazione fuori dal report e senza riportare il valore.
5. Mantenere separati i finding per file binari non scansionati dai finding testuali.

Questo documento registra le evidenze del triage; non dichiara il repository privo di segreti e non apre i gate Goose o task.


## Evoluzione dell'auditor sul branch PR

Dopo le verifiche Termux è stato aggiornato il codice repository per riconoscere archivi `.gz` e sottoporre a secret scan il payload decompresso esclusivamente in memoria:
- decompressione solo per file con estensione `.gz` e magic header gzip valido;
- limite massimo di 1 MiB per payload decompresso e 10 MiB aggregati, coerente con il budget dello scanner;
- rifiuto/skip bloccante di gzip malformati, payload oltre limite, contenuto con NUL o testo non UTF-8;
- nessuna esecuzione, scrittura o persistenza del payload;
- il report espone il conteggio `compressed_files_scanned`; i finding mantengono il path dell'archivio e la linea del testo decompresso.

Test aggiunti: rilevamento di un token sintetico in gzip senza esporne il valore, rifiuto di archivi malformati/sovradimensionati e limite aggregato contro decompression-bomb. CI push run #1959 (run ID `48668547223`) SUCCESS: repository validation, router regression e **317 test TAB**.

Questa modifica è nel branch PR, non nel bundle installato su Termux (`2026.12.10-r3.2`). Non è stata installata né attivata sul dispositivo. Il report Termux storico resta quindi invariato: il file gzip era stato controllato manualmente in memoria senza finding, ma l'auditor installato continua a segnalarlo come binario non scansionato. Per usare il nuovo percorso occorrono un bundle versionato successivo, una nuova autorizzazione R4 e una verifica sul dispositivo.

Il supporto gzip rimuove un limite del controllo, ma **non risolve i candidati high-entropy testuali**. Il candidato path-like nella frase di `notes` resta non confermato; le altre sequenze non sono state tutte riviste individualmente. Nessuna allowlist è stata aggiunta e l'audit non è dichiarato superato.
