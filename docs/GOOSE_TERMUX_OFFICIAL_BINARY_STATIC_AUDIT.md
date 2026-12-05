# Goose official Termux candidate — static binary inspection

**Data dell'osservazione: 4 dicembre 2026.** Ispezione eseguita sul dispositivo Termux principale dall'utente, senza avviare il programma.

## Provenienza e integrità dell'archivio

- Release upstream: [Goose v1.60.2](https://github.com/aaif-goose/goose/releases/tag/v1.60.2).
- Asset: `goose-aarch64-unknown-linux-musl.tar.bz2`.
- SHA-256 atteso/pubblicato per l'archivio: `e5c73e19d9954dc72aae0c4581c97f9ed8339559dbd11b6b0c645e1875b845ee`.
- Verifica locale: `sha256sum -c` ha restituito `OK`.
- L'archivio contiene `./goose` e nessun altro file.

## Evidenze sul file estratto

Percorso di staging:

`$HOME/goose-official-staging-v1.60.2-retry/payload/goose`

| Controllo | Evidenza osservata |
|---|---|
| Dimensione | 146 MiB (output `ls -lah`) |
| Permessi | `0700`, proprietario `u0_a1243` |
| Formato | ELF 64-bit LSB executable |
| Architettura | AArch64 |
| Linking | `statically linked`, secondo `file` |
| ELF type | `EXEC` |
| Program headers | 7; nessun segmento `INTERP` nell'output di `readelf -l` |
| SHA-256 del binario | `2b55d8166292bdb5ffa2f389f9e6e2fc4d9fde903892ade060088906aad71761` |
| Build ID | `e6f43e9f715204cad1e4a600ce8cb769e6a378fb` |

L'assenza del segmento `INTERP` è coerente con il linking statico riportato da `file`: l'ELF non dichiara un interprete dinamico esterno tramite quel segmento.

## Interpretazione e limiti

Le evidenze confermano che l'asset ufficiale verificato contiene un eseguibile Linux ELF AArch64 staticamente linkato. L'architettura coincide con AArch64 del dispositivo e la build è quindi un candidato tecnicamente plausibile da sottoporre a ulteriori verifiche in Termux.

Questa ispezione **non** dimostra:
- che Android/Bionic possa eseguire correttamente il binario musl sul dispositivo;
- che tutte le syscall e le interfacce richieste siano compatibili;
- che le funzionalità Goose, incluse code-mode/V8 ed estensioni, funzionino;
- che il binario sia sicuro o isolato dal resto delle risorse accessibili allo stesso Android UID.

Il checksum dell'archivio verifica la corrispondenza con il digest upstream; il digest del binario estratto è registrato come identificatore locale e non è presentato come checksum upstream indipendente.

## Stato operativo e prossimi controlli

- Il binario è stato soltanto estratto in staging e ispezionato con `file`, `sha256sum` e `readelf`.
- **Goose non è stato eseguito.**
- Nessun installer è stato avviato; nessun binario esistente è stato sostituito; nessuna configurazione Goose o segreto è stato letto.
- Nessun test runtime, task TAB, pubblicazione o deployment è stato eseguito.
- Il gate TAB resta chiuso: `GOOSE_EXECUTION_GATE_PASSED = False`.

Prima di considerare un test sintetico occorrono ulteriori verifiche statiche ELF e una valutazione esplicita del profilo temporaneo e dell'endpoint mock. Un eventuale test runtime resta soggetto alle condizioni del gate e a una distinta autorizzazione one-shot; questa documentazione non costituisce tale autorizzazione.


## Seconda ispezione ELF read-only

Controllo aggiuntivo eseguito dall'utente il 4 dicembre 2026 con `readelf`:

- La ricerca delle sezioni `.interp`, `.dynamic`, `.dynsym`, `.dynstr` e `.gnu.version` non ha restituito corrispondenze.
- `readelf -d` non ha mostrato una dynamic section.
- `readelf -n` ha riportato il solo build ID GNU già registrato: `e6f43e9f715204cad1e4a600ce8cb769e6a378fb`.
- `readelf -A` ha restituito `BuildAttributes { }`, senza attributi AArch64 aggiuntivi esposti.

Questi risultati sono coerenti con l'assenza di una tabella di dipendenze dinamiche ELF. Non sono una prova di compatibilità runtime con Android/Bionic, né escludono incompatibilità a livello di syscall, librerie o funzionalità applicative.

Il controllo è stato esclusivamente in lettura; Goose non è stato eseguito.


## Terza ispezione ELF: simboli, componenti e metadati toolchain

**Data dell'osservazione: 5 dicembre 2026.** L'utente ha eseguito controlli read-only sullo stesso binario in staging. Goose non è stato avviato.

### Sezioni e simboli

L'output di `readelf -SW` mostra, tra le altre, le sezioni `.text`, `.rodata`, `.tdata`, `.tbss`, `.data.rel.ro`, `.data`, `.bss`, `.comment`, `.symtab` e `.strtab`.

- La sezione `.symtab` è presente (dimensione riportata: `0xd4c4a8`) e `.strtab` è presente (dimensione: `0x1a25b75`).
- Il conteggio prodotto dal comando dell'utente è di **580.999 voci simbolo**.
- I nomi dei simboli includono crate/moduli Rust riconoscibili e riferimenti a codice Goose; ciò è coerente con un binario Rust non stripped.
- La presenza di simboli e stringhe identifica codice/linkage incorporato, ma non prova che una funzione sia raggiungibile in una particolare modalità di esecuzione.

### Componenti identificabili dai simboli e dalle stringhe

I campioni restituiti dall'ispezione includono riferimenti a:

- **Runtime asincrono:** Tokio e futures.
- **HTTP e autenticazione:** Reqwest, HTTP e OAuth2.
- **Persistenza:** SQLx e SQLite.
- **MCP:** `rmcp`, trasporti e servizi client/server, oltre a codice Goose MCP client/server.
- **ACP e JSON-RPC:** `agent-client-protocol`, schema ACP e attori JSON-RPC.
- **Agenti ed estensioni:** session runtime, provider manager, extension manager/configuration, tool snapshot, session hooks e servizi agent.
- **Altre aree applicative:** scheduler, sessioni CLI, gestione ricette, provider registry e codice provider.
- **Crittografia nativa ARM/OpenSSL:** le stringhe campionate riportano routine ARMv8 per AES-GCM, Montgomery multiplication e GHASH, con riferimenti SPDX/CRYPTOGAMS.

Questi risultati sono indizi statici sui componenti presenti nel file. Non equivalgono a una distinta completa delle dipendenze, non stabiliscono le feature Cargo abilitate e non attestano la disponibilità o il corretto funzionamento di tali componenti su Android.

### Metadati della toolchain

Il contenuto della sezione `.comment` riporta:

- `rustc version 1.99.0 (b940084d7 2026-09-28)`;
- `GCC: (GNU) 9.4.0`;
- `GCC: (Ubuntu 11.4.0-1ubuntu1~22.04.3) 11.4.0`.

I metadati identificano versioni dichiarate dai componenti di compilazione presenti nell'ELF; non bastano da soli a ricostruire l'intera toolchain, i flag o l'ambiente di build.

### Limiti e lettura dei risultati

La ricerca eseguita dall'utente per nomi come V8, Deno, JavaScript, Wasmtime, WASM, sandbox e seccomp ha prodotto un campione limitato di righe. Poiché il comando mostrava soltanto le prime corrispondenze e il filtro sui simboli era limitato alle prime 70 righe, **l'assenza di tali nomi nel campione non dimostra che le relative funzionalità o librerie siano assenti dal binario**.

L'ispezione non dimostra:
- compatibilità con Android/Bionic o con le syscall disponibili sul dispositivo;
- funzionamento di rete, TLS, OAuth, SQLite, MCP, ACP, estensioni o scheduler in Termux;
- presenza/assenza definitiva di V8, code-mode, sandboxing o runtime WASM;
- isolamento di processi o accesso limitato alle risorse dell'UID Android.

Nessun comando ha eseguito il binario. Non sono stati letti file di configurazione Goose, credenziali o segreti. Il gate TAB resta chiuso: `GOOSE_EXECUTION_GATE_PASSED = False`.



## Quarta ispezione read-only: stringhe mirate e simboli di rete

**Data dell'osservazione: 5 dicembre 2026.** L'utente ha eseguito una ricerca di stringhe e simboli sul medesimo eseguibile in staging. Goose non è stato avviato.

### Come interpretare i conteggi delle stringhe

Il comando ha riportato questi conteggi per le espressioni regolari usate:

| Categoria del filtro | Corrispondenze |
|---|---:|
| JavaScript / V8 / WASM | 523 |
| Sandbox / sicurezza | 327 |
| Android / libc / musl | 95 |
| Processi / syscall | 38 |
| TLS / crittografia | 2.431 |
| Rete / protocolli | 1.994 |

I conteggi sono **conteggi di corrispondenze testuali, non conteggi di librerie, simboli o funzionalità**. I campioni forniti mostrano che diversi filtri sono troppo permissivi o intercettano dati non interpretabili:

- Il filtro JavaScript/V8/WASM restituisce anche sequenze apparentemente binarie o frammenti senza un identificatore riconoscibile. Il numero 523 non prova la presenza di V8, Deno, QuickJS, Wasmtime o di un runtime WASM.
- Il filtro Android/libc/musl restituisce campioni come sequenze di caratteri non interpretabili contenenti sottostringhe simili a `NDK`; non identifica una dipendenza Android/Bionic né una build specifica per Android.
- Il filtro sandbox/sicurezza intercetta in larga parte nomi di campi, tipi e strutture dello schema MCP (per esempio `inputSchema`, `ToolAnnotations`, `RootsCapabilities` e `ElicitRequestParams`). Queste corrispondenze descrivono il protocollo e non dimostrano sandboxing, seccomp, Landlock o isolamento del processo.
- I conteggi TLS e rete sono compatibili con le numerose stringhe di librerie e protocolli presenti, ma non quantificano componenti distinti né provano che siano operativi sul dispositivo.

Di conseguenza i conteggi sono conservati come output del comando, ma non vengono usati come prova positiva o negativa della presenza di quei runtime o meccanismi.

### Evidenze più specifiche nei simboli e nelle stringhe

Tra i campioni leggibili sono presenti:

- Riferimenti a `axum_server`, `TcpListener`, `TcpStream` e `rustls`, coerenti con codice per server HTTP/TLS e listener TCP.
- Tipi e funzioni del trasporto MCP su socket Unix, inclusi `UnixSocketHttpClient`, `connect_over_unix_socket` e `streamable_http_client`.
- Stringhe riferite a HTTP/2, `text/event-stream`, `Mcp-Session-Id` e `Last-Event-Id`, coerenti con componenti di comunicazione HTTP e streaming.
- Riferimenti a OAuth e a flussi/provider remoti, già coerenti con i componenti identificati nella terza ispezione.

I nomi dei simboli sono riferimenti a codice Rust incorporato e monomorfizzato. Non costituiscono da soli prova che i listener vengano avviati in ogni modalità, che le connessioni siano raggiungibili dall'esterno o che i trasporti funzionino correttamente in Termux. Le righe di simboli mostrate non forniscono inoltre una mappatura completa delle syscall o delle API native effettivamente invocate.

### Conclusioni aggiornate e limiti

L'ispezione rafforza l'evidenza statica della presenza di componenti per comunicazione HTTP/TLS, TCP e trasporto MCP su socket Unix. Non risolve invece le domande su V8/code-mode/WASM, sandboxing, compatibilità Android/Bionic o disponibilità delle syscall.

Restano quindi non dimostrati:
- la compatibilità runtime del binario Linux musl con Android/Bionic sul dispositivo;
- il funzionamento effettivo di listener TCP, TLS, OAuth e socket Unix in Termux;
- la presenza o assenza definitiva di un runtime JavaScript/WASM e delle modalità code-mode;
- l'esistenza di un confine di isolamento per processi, filesystem, rete o risorse dell'UID Android.

Nessun comando ha eseguito Goose. Non sono stati letti file di configurazione, credenziali o segreti. Il gate TAB resta chiuso: `GOOSE_EXECUTION_GATE_PASSED = False`.



## Quinta verifica: compatibilità del candidato con l'adapter TAB esistente

**Data della verifica: 5 dicembre 2026.** È stato esaminato in sola lettura il codice dell'adapter Goose nella branch `feature/tab-v1ad-primary-termux-goose`, in particolare `coordination/worker/goose_executor.py` e `coordination/worker/execution.py`. Non è stata invocata alcuna funzione di esecuzione.

### Bloccanti individuati

1. **Percorso del binario.** `_validate_home_and_binary()` richiede che Goose sia un file eseguibile collocato in una directory chiamata `bin`, sotto il prefisso Termux. Il binario attuale è invece in `$HOME/goose-official-staging-v1.60.2-retry/payload/goose`. Il candidato in staging non soddisfa il contratto di percorso dell'adapter.
2. **HOME e configurazione.** `_probe()` passa al processo `HOME=$HOME` e `XDG_CONFIG_HOME=$HOME/.config`; `execute_goose()` usa inoltre la home Termux corrente come HOME, XDG config e cache. L'adapter non predispone un profilo temporaneo isolato e, nel percorso attuale, esporrebbe al processo Goose la configurazione personale della home principale.
3. **Workspace.** L'adapter richiede che la workspace sia una directory reale, di proprietà dell'utente e contenuta nella home. Questo vincolo non costituisce isolamento rispetto ad altri file della stessa home.
4. **Gate.** `GOOSE_EXECUTION_GATE_PASSED` è ancora costante `False`; `require_goose_execution_gate()` blocca prima dei probe e prima dello spawn, indipendentemente da policy e flag CLI.
5. **Limiti del processo.** Il codice stesso documenta che timeout, limiti output e terminazione del process group sono controlli best-effort, non una sandbox kernel; non è previsto isolamento della rete e le estensioni mantengono i permessi dello stesso Android UID.

### Conseguenza operativa

Il binario attualmente in staging non può essere sottoposto al percorso TAB esistente senza prima risolvere il requisito del percorso eseguibile. Copiarlo nel prefisso Termux sarebbe una modifica al dispositivo e non è stata eseguita né autorizzata in questa fase. Anche risolvere il solo percorso non sarebbe sufficiente: prima di un test serve una revisione del codice per supportare un HOME/XDG temporaneo e vuoto, con directory e permessi verificati, e un piano esplicito per impedire il caricamento di estensioni/configurazioni personali. Un HOME temporaneo riduce l'esposizione accidentale della configurazione, ma **non** isola Goose dalle altre risorse accessibili allo stesso UID Android.

### Decisione

Il test runtime attraverso TAB resta bloccato. Non è corretto aggirare l'adapter eseguendo direttamente il binario in staging, perché ciò non verificherebbe il percorso TAB e non risolverebbe il confine same-UID. Il gate resta `GOOSE_EXECUTION_GATE_PASSED = False`; la precedente autorizzazione one-shot non viene riutilizzata.

Nessuna configurazione personale è stata letta. Nessun binario è stato copiato o installato. Goose non è stato eseguito.
