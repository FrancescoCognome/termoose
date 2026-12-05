# Goose come esecutore locale su Termux

**Stato:** decisione architetturale approvata il 28 novembre 2026; progettazione dei confini operativi da completare. Nessuna modifica runtime o deployment autorizzata da questo documento.

## Decisione

Goose resta il braccio esecutivo locale di Termoose e continua a essere eseguito su **Termux sul dispositivo Android**. È l'agente che materialmente svolge il lavoro delegato e gli audit: esplora il repository, esegue controlli e test, raccoglie evidenze, diagnostica problemi e prepara modifiche verificabili.

Non si sposta l'intero agente su una VM o su un altro host e non si ricollocano i servizi Termux già distribuiti solo per introdurre TAB. L'architettura deve preservare il runtime esistente e aggiungere confini espliciti attorno alle capacità concesse a Goose.

Questa decisione conferma il ruolo di Goose; **non** equivale ad autorizzare accesso illimitato al dispositivo, né risolve da sola il gate di sicurezza dell'esecuzione di task remoti.

## Ruoli

- **ChatGPT / supervisore:** definisce obiettivo, scope, criteri di accettazione e autorizzazioni; legge report e diff; decide merge e attività che richiedono approvazione.
- **TAB worker su Termux:** riceve task Git, li valida secondo policy locale, acquisisce claim, applica limiti indipendenti dal modello e coordina l'esecuzione. Il task remoto è input non attendibile, non una concessione di permessi.
- **Goose su Termux:** esegue materialmente il lavoro e gli audit nell'ambito delle capacità disponibili; non modifica la policy TAB e non amplia autonomamente il proprio scope.
- **Servizi Termoose esistenti:** router, Agenda, Mindwtr, modelli e altri componenti restano dove sono. Non devono essere spostati o riconfigurati per soddisfare TAB.
- **Adapter e gateway locali:** espongono, quando necessario, operazioni di servizio ristrette e verificabili senza distribuire credenziali generiche al modello.

## Accesso per capacità e per incarico

L'accesso viene concesso per singolo task, con il principio del minimo privilegio:

1. **Repository:** checkout e branch dedicato; lettura e scrittura limitate ai path dichiarati.
2. **Audit del runtime:** raccolta inizialmente read-only di inventari, configurazioni non segrete, stato dei servizi e risultati dei test. Le evidenze devono riportare fonte e data e non devono includere segreti o dati personali non necessari.
3. **Servizi Termoose:** accesso tramite adapter/API locali con operazioni allowlist, validazione degli argomenti, limiti e autenticazione dedicata. Preferire endpoint di sola lettura per gli audit.
4. **Operazioni mutative:** scrittura su calendario/Mindwtr, modifica di configurazioni, riavvio di servizi, installazioni, gestione processi, porte o modelli richiedono scope e autorizzazione espliciti separati. Un task non può auto-concederseli.
5. **Dispositivo e dati personali:** nessun accesso general-purpose. Rish, ADB, filesystem condiviso, storage Android e credenziali sono capacità distinte da concedere solo quando indispensabili e autorizzate.

Un gateway su loopback non è automaticamente un confine di sicurezza: occorrono autenticazione, ACL per operazione, scope per task, protezione da replay dove pertinente e verifica dei permessi effettivi del processo. Non inserire token o segreti nei task, prompt, report o log.

## Audit come funzione primaria

Goose è l'esecutore materiale degli audit, non l'autorità che certifica da solo il proprio lavoro. Un audit deve:

- dichiarare obiettivo, perimetro, data, fonti e comandi/strumenti utilizzati;
- distinguere osservazioni, inferenze, proposte e modifiche;
- preferire raccolta read-only e fixture sintetiche;
- conservare evidenze minimizzate e riproducibili, senza segreti;
- riportare limiti, errori, copertura e controlli non eseguiti;
- non correggere automaticamente ciò che individua, salvo che il task autorizzi separatamente la remediation;
- produrre report e, per modifiche al repository, branch/PR con test e diff.

Un audit che richiede accesso a dati personali o credenziali deve essere ristretto e motivato; il report contiene risultati minimizzati, non copie dei dati.

## Sicurezza: vincolo ancora aperto

Il fatto che Goose resti su Termux preserva l'architettura installata, ma significa anche che il processo può ereditare i permessi Android/Termux disponibili alla sua app. Il Developer Extension e la shell non sono confinati dal solo prompt, dalla working directory o dal branch Git. Le modalità di approvazione non sono sandbox OS.

Prima che TAB invochi Goose automaticamente su task remoti occorre quindi:

- verificare versione, percorso CLI ed estensioni effettivamente abilitate;
- definire un profilo TAB separato dalla configurazione personale di Goose;
- dimostrare controlli effettivi su filesystem, processi figli e rete, oppure mantenere TAB in modalità Git-only;
- testare tentativi di accesso a `$HOME`, configurazioni, credenziali, storage condiviso e path esterni;
- verificare timeout, arresto del process group, limiti output e comportamento fail-closed;
- usare prima dry-run e fixture sintetiche.

Il profilo TAB dovrà inoltre usare un `GOOSE_PATH_ROOT` separato, non importare segreti/configurazioni personali, disabilitare Developer ed Extension Manager e caricare soltanto estensioni MCP dedicate con strumenti allowlist. Queste misure riducono la superficie di attacco ma **non** sostituiscono il confine OS richiesto dal gate.

Non si presume che PRoot, un wrapper di comandi o un gateway API, da soli, forniscano isolamento OS. Se Termux non consente un confine verificabile per l'esecuzione automatica, si mantiene Goose su Termux per l'uso locale esplicitamente supervisionato e TAB non lo invoca automaticamente con privilegi non confinati. Un'eventuale accettazione del rischio non confinato richiede una decisione informata separata; non è inclusa in questa approvazione architetturale.

## Preflight del dispositivo Termux (28 novembre 2026)

Inventario comunicato dall'utente, raccolto con comandi di sola lettura:

| Componente | Rilevamento |
|---|---|
| Goose CLI | `goose --version` restituisce `1.6.0`; l'associazione dpkg del percorso al pacchetto `goose` è in conflitto con i metadati del pacchetto Termux `pressly/goose` (tool per migrazioni DB). Provenienza effettiva del file non ancora dimostrata |
| Git | `2.56.1` |
| Python | `3.14.8` |
| GitHub CLI (`gh`) | `2.106.0`, installato dall'utente il 28 novembre 2026 |
| `GOOSE_PATH_ROOT` | non configurato; Goose usa il profilo personale standard |

Il precedente preflight riportava `1.6.0` come versione della CLI, ma il controllo successivo ha identificato il pacchetto Termux proprietario `goose 3.29.0-1` senza ancora riconciliare il numero di versione del pacchetto con quello esposto dalla CLI upstream. Le release upstream citate di seguito (`v1.61.1`, `v1.61.0`, `v1.60.2`) erano state individuate tramite fonti aggregate e non dimostrano quale release sia incorporata nel pacchetto installato. Prima di progettare l'adapter o scegliere un canale di aggiornamento occorre acquisire `goose --version`, verificare i metadati e la ricetta del pacchetto Termux e confrontarli con le release upstream. **Nessun aggiornamento è autorizzato o è stato eseguito.**

GitHub CLI è stato installato dall'utente tramite il pacchetto Termux (`gh 2.106.0`). L'utente ha successivamente completato il login interattivo a `github.com` con `gh auth login --hostname github.com --git-protocol https --web`. `gh auth status` ha confermato l'account `FrancescoCognome`, protocollo HTTPS e scope `gist`, `read:org`, `repo`, `workflow`; `gh repo view FrancescoCognome/termoose` ha restituito correttamente i metadati del repository. L'accesso da Termux al repository è quindi verificato. GitHub CLI ha segnalato che le credenziali sono salvate in testo non cifrato nel file `~/.config/gh/hosts.yml`: proteggere il file, non copiarlo nel repository e non condividere token o contenuti del file.

### Esito del controllo di provenienza e aggiornabilità del binario (28 novembre 2026)

L'utente ha eseguito un controllo locale di sola lettura sul binario Goose:

| Campo | Evidenza |
|---|---|
| Percorso risolto da `command -v goose` | `/data/data/com.termux/files/usr/bin/goose` |
| Formato | ELF 64-bit LSB PIE, ARM AArch64, dinamicamente collegato |
| Target Android | interpreter `/system/bin/linker64`, Android API 24 |
| Toolchain dichiarata nel binario | Android NDK r28 (13676358) |
| SHA-256 | `fe0576cdeca1168a5cebb49b2b11d0c3fe5e18a6b78afba8b82aae64def9ec27` |
| Proprietario dpkg | pacchetto Termux `goose` |
| Versione pacchetto installata | `3.29.0-1` |
| Versione pacchetto disponibile | `3.30.2` |
| `GOOSE_PATH_ROOT` | non configurato |

Il controllo successivo ha mostrato che `goose --version` restituisce `1.6.0`. `dpkg -S` associa il percorso al pacchetto Termux `goose`, ma questa sola associazione **non dimostra che i byte attualmente presenti siano quelli installati dal pacchetto**. La metadata APT identifica infatti il pacchetto `goose` come `pressly/goose` (Homepage `https://pressly.github.io/goose`), cioè il tool di migrazione database, non Goose AI di Block. Il numero CLI `1.6.0` e il pacchetto Termux `3.29.0-1`/candidato `3.30.2` appartengono quindi a identificatori/versionamenti non riconciliati e potenzialmente a software differenti. È possibile che il binario sia stato sovrascritto dopo l'installazione del pacchetto, ma questa è un'ipotesi da verificare, non un fatto accertato.

`goose update --help` documenta un updater interno della CLI, con opzione stabile predefinita e opzione canary. Questo meccanismo è distinto dall'aggiornamento del pacchetto Termux tramite `pkg`. L'esistenza di un pacchetto aggiornabile a `3.30.2` non dimostra che tale aggiornamento sia compatibile con il profilo, le estensioni, il provider o le sessioni locali.

**Esito e vincoli:** nessun aggiornamento è stato eseguito; non è stato invocato `goose update` né `pkg upgrade`. La versione upstream effettiva, la provenienza del pacchetto rispetto al progetto upstream e la compatibilità dell'aggiornamento restano da verificare. Prima di scegliere il canale di aggiornamento occorre acquisire `goose --version` e i metadati non sensibili del pacchetto (`apt show goose` o equivalente), quindi confrontare il changelog e le istruzioni del repository Termux che distribuisce il pacchetto. Non condividere configurazioni Goose, token o credenziali.

### Esito del terzo preflight (28 novembre 2026)

L'utente ha verificato il contratto CLI di `goose run --help`. La versione locale espone input da file o stdin (`--instructions -`), testo inline (`--text`), istruzioni di sistema aggiuntive (`--system`), ricette, modalità `--no-session`, limiti `--max-tool-repetitions` e `--max-turns`, opzioni per estensioni e override provider/modello. Queste opzioni sono state soltanto ispezionate: non è stato eseguito alcun task con `goose run`. `--no-session` evita la creazione/riutilizzo di un file di sessione, ma non costituisce un confine di sicurezza né limita da solo filesystem, processi o rete.

Il controllo `gh auth status` ha confermato che GitHub CLI **non è ancora autenticato** su alcun host. Il successivo passo previsto è il login interattivo via browser Android con `gh auth login --hostname github.com --git-protocol https --web`. Nessun token o codice di verifica deve essere copiato in task, repository, log o conversazioni.

### Esito del secondo preflight (28 novembre 2026)\n\nL'utente ha eseguito `goose --help` e un'ispezione locale dei soli nomi delle estensioni e dei relativi flag. La CLI espone i sottocomandi `run`, `update`, `session`, `mcp` e `schedule`; questo conferma la presenza di un'interfaccia non interattiva (`run`), ma non ne documenta ancora in modo sufficiente il contratto né i limiti di sicurezza. Le estensioni rilevate sono `autovisualiser enabled=true` e `developer enabled=true`. Il comando di estrazione ha stampato due volte l'ultima voce per un difetto nel flush finale dello script `awk`; il duplicato non è evidenza di due istanze Developer.\n\n**Finding operativo:** Developer risulta abilitata nel profilo personale. In coerenza con il gate, non collegare task remoti a questo profilo e non invocare `goose run` da TAB. Occorre prima definire un profilo TAB separato e dimostrare i confini OS effettivi. Nessun comando Goose è stato eseguito per svolgere task e nessuna configurazione è stata modificata.\n\nPrima di abilitare V1-D occorre completare questo preflight:

1. autorizzare e pianificare l'aggiornamento Goose, conservando una via di rollback e verificando compatibilità con provider, modello, estensioni e sessioni esistenti;
2. completato: raccolti localmente i nomi delle estensioni e i flag `enabled`, senza condividere valori di configurazione o segreti;
3. verificare su una versione supportata la disponibilità e il comportamento effettivo di `GOOSE_PATH_ROOT`, dei filtri `available_tools` e delle opzioni per disabilitare le estensioni non necessarie;
4. predisporre un profilo TAB separato senza copiare configurazione, sessioni o segreti personali;
5. completato: `gh 2.106.0` installato dall'utente; autenticazione HTTPS verificata e accesso al repository confermato con `gh repo view`. Gli scope effettivi sono `gist`, `read:org`, `repo`, `workflow`; non sono stati condivisi token. Le credenziali risultano salvate in testo non cifrato nel file locale di configurazione e devono restare fuori da Git;
6. eseguire test di dry-run e audit sintetici prima di collegare task remoti a Goose.

Riferimenti upstream consultati:
- [Goose releases](https://github.com/aaif-goose/goose/releases) — release `v1.60.2` del 20 novembre 2026.
- [Goose v1.6.0 release](https://newreleases.io/project/github/aaif-goose/goose/release/v1.6.0) — release storica, circa 14 mesi prima del preflight.
- [GitHub CLI: installazione Android/Termux](https://github.com/cli/cli/blob/trunk/docs/install_linux.md#android) — pacchetto community `pkg install gh`.
- [Goose configuration files](https://goose-docs.ai/docs/guides/config-files/) — configurazione estensioni e `available_tools`.
- [Goose environment variables](https://goose-docs.ai/docs/guides/environment-variables/) — `GOOSE_PATH_ROOT`.

## Conseguenze sul piano di lavoro

- TAB coordinator e Git adapter restano locali a Termux e non devono interferire con router o servizi esistenti.
- La prima capacità Goose da integrare è repository-only, seguita da dry-run e audit read-only su fixture.
- Le integrazioni runtime avvengono una alla volta tramite adapter con contratti e test.
- Ogni remediation è un task distinto dalla fase di audit.
- V1-D (Goose adapter) resta bloccata dal gate di sicurezza; V1-E (deployment rehearsal) richiede piano, backup/rollback e autorizzazione separata.
- I check CI verificano il repository e i test sintetici: **non** dimostrano i permessi effettivi di Goose su Android/Termux né sostituiscono le prove sul dispositivo.
- Nessun merge, deployment, installazione o modifica al telefono deriva da questa decisione.

Riferimenti: [design TAB](TERMOOSE_AGENT_BRIDGE_DESIGN.md), [gate sicurezza Goose](TAB_GOOSE_SECURITY_GATE.md), [registro decisioni](DECISIONS.md).


### Esito del quarto preflight: collisione del nome pacchetto/binario (28 novembre 2026)

L'utente ha completato i controlli read-only seguenti:

| Comando | Risultato |
|---|---|
| `goose --version` | `1.6.0` |
| `apt show goose` | `Package: goose`; `Version: 3.30.2`; `Maintainer: @termux`; `Homepage: https://pressly.github.io/goose`; sorgente APT `https://termux.danyael.xyz/termux/termux-main`, suite `stable/main aarch64` |
| `pkg list-installed` (controllo precedente, stesso preflight) | `goose 3.29.0-1` installato, aggiornabile a `3.30.2` |
| `dpkg -S /data/data/com.termux/files/usr/bin/goose` | associa il percorso al pacchetto `goose` |

La versione riportata da `apt show` è la versione candidata disponibile nel repository, non la versione installata: la versione installata resta `3.29.0-1` secondo `pkg list-installed`. La Homepage identifica il pacchetto Termux come **Pressly Goose**, un tool di migrazione database, distinto da **Goose AI** (agente di Block). Il comando `goose --version` restituisce invece `1.6.0`.

**Conclusione provvisoria:** esiste una collisione o incongruenza tra il nome del pacchetto Termux e il binario attualmente risolto dalla shell. `dpkg -S` indica solo quale pacchetto dichiara di possedere il path; non verifica che il file presente corrisponda al payload installato. Il formato ELF Android e l'hash SHA-256 già raccolti identificano il file corrente, ma da soli non ne provano la provenienza. Una possibile sovrascrittura manuale del binario è da verificare.

**Divieto precauzionale:** non eseguire `pkg upgrade`, `apt install --only-upgrade goose`, `goose update` o reinstallazioni finché la discrepanza non è chiarita. L'upgrade del pacchetto Pressly potrebbe sostituire il binario Goose AI, se il percorso è stato sovrascritto; l'updater interno potrebbe invece agire sul binario AI. Non assumere che i due meccanismi siano intercambiabili.

Prossimo controllo locale, sempre read-only: verificare l'integrità rispetto al database dpkg e il contenuto dichiarato dal pacchetto, senza mostrare configurazioni o segreti:
- `dpkg -V goose`
- `dpkg -s goose`
- `dpkg -L goose | grep -E '/bin/goose$'`
- `apt-cache policy goose`

In seguito confrontare l'hash del file con il payload del pacchetto installato (se disponibile localmente) e con la ricetta/sorgente del repository Termux. Solo dopo si potrà stabilire se il binario Goose AI è stato installato manualmente in un path appartenente a un altro pacchetto, se il pacchetto Termux è stato modificato o se esiste un'altra spiegazione.

Nessun aggiornamento o modifica runtime è stato eseguito o autorizzato.


### Esito del quinto preflight: verifica dpkg e ricostruzione della cronologia (28 novembre 2026)

L'utente ha completato i controlli read-only richiesti:

| Controllo | Risultato |
|---|---|
| `dpkg -V goose` | `??5?????? /data/data/com.termux/files/usr/bin/goose` |
| `dpkg -s goose` | `Package: goose`; `Status: install ok installed`; `Version: 3.29.0-1`; `Maintainer: @termux`; Homepage Pressly Goose |
| `dpkg -L goose` | dichiara `/data/data/com.termux/files/usr/bin/goose` |
| `apt-cache policy goose` | Installed `3.29.0-1`; Candidate `3.30.2`; repository `https://termux.danyael.xyz/termux/termux-main`, `stable/main aarch64` |

Il carattere `5` nell'output di `dpkg -V` segnala una differenza nel checksum MD5 rispetto al valore registrato da dpkg per quel file. Gli altri caratteri `?` non forniscono verifiche positive. Questo è un riscontro concreto che il contenuto attuale di `/data/data/com.termux/files/usr/bin/goose` non coincide con il checksum atteso dal database del pacchetto installato. Non identifica però chi o quale operazione abbia modificato il file, né prova da solo la provenienza del binario corrente.

La cronologia della conversazione allegata (`Kai + Goose - Parte 1.md`) aggiunge elementi importanti:

1. **Installer CLI ufficiale:** in un passaggio precedente l'installer ha mostrato `Custom provider added: GroqCloud`, `Configuration saved successfully` nel percorso `~/.config/goose/config.yaml` e l'avviso che `~/.local/bin` non era nel PATH. La procedura proposta era aggiungere `$HOME/.local/bin` al PATH. Questo documenta un'installazione dell'agente CLI in `~/.local/bin` e la configurazione del provider, ma non dimostra che il binario presente oggi in `$PREFIX/bin/goose` sia lo stesso file.
2. **Tentativo di compilazione da sorgente:** la cronologia registra un tentativo di build Rust in `~/goose`, con errore/panic relativo a `rustls-platform-verifier` su Termux. Non risulta una build da sorgente completata con successo in quel passaggio.
3. **Download della build community:** è documentato il download dell'archivio `goose-termux-aarch64.tar.bz2` dalla release di `shawn111/goose` (circa 27,93 MiB). L'estrazione in `~` fallì perché esisteva già la directory `~/goose` del repository sorgente.
4. **Comandi di installazione con esito problematico:** dopo il conflitto, la cronologia registra tentativi di spostare `goose` in `$PREFIX/bin`; l'analisi contestuale rilevò che il comando poteva aver spostato la directory del sorgente invece del binario. Fu poi impartita una pulizia di `$PREFIX/bin/goose`, seguita da tentativi di estrazione in `/tmp` che fallirono per `Permission denied`. Fu suggerito `$TMPDIR`, ma nei passaggi recuperati non è presente una conferma verificabile dell'estrazione riuscita e dell'installazione finale da quel percorso.
5. **Errore di rete successivo:** la cronologia documenta un errore di connessione a `api.groq.com` e una risposta HTTP 404 al test `curl` su `/openai/v1/models`; questo non è una prova di integrità o provenienza del binario.

**Interpretazione aggiornata:** l'ipotesi che il binario AI sia stato copiato manualmente sopra il path registrato dal pacchetto Termux è ora più plausibile, perché la verifica MD5 fallisce e la cronologia contiene tentativi di sostituzione manuale. Rimane tuttavia una ricostruzione, non una catena di custodia completa: l'installer ufficiale aveva anche usato `~/.local/bin`, e la cronologia disponibile non dimostra esattamente quale file sia stato copiato nell'attuale `$PREFIX/bin/goose` né quando.

**Stato operativo e vincoli invariati:**
- Non eseguire `pkg upgrade`, `apt install --only-upgrade goose`, `goose update`, reinstallazioni, copie o rimozioni finché non è stata ricostruita la provenienza.
- Non cancellare `~/.local/bin/goose`, `$PREFIX/bin/goose`, `~/goose` o l'archivio scaricato: potrebbero essere utili per confronti read-only e rollback.
- Non condividere `~/.config/goose/config.yaml`, file di credenziali, chiavi API o token.
- Prossimo passo: confronto read-only dei metadati e degli hash di entrambi i percorsi, se `~/.local/bin/goose` esiste, e verifica dell'hash del payload del pacchetto Termux installato (se la cache .deb è disponibile). Verificare anche l'identità della build community tramite release/tag e checksum pubblicato, se presente.
- Nessun aggiornamento o intervento runtime è stato eseguito o autorizzato.


### Esito del sesto preflight: percorsi multipli e identificazione storica della build (28 novembre 2026)

L'utente ha fornito ulteriori verifiche read-only sullo stato corrente:

| Controllo | Risultato |
|---|---|
| `command -v goose` | `/data/data/com.termux/files/usr/bin/goose` |
| `ls -l $PREFIX/bin/goose` | file regolare, 96.862.592 byte, timestamp filesystem `Aug 28 2025`, permessi `-rwx------` |
| `file $PREFIX/bin/goose` | ELF 64-bit PIE, AArch64, dinamicamente collegato, interpreter Android `/system/bin/linker64`, Android 24, NDK r28c |
| SHA-256 | `fe0576cdeca1168a5cebb49b2b11d0c3fe5e18a6b78afba8b82aae64def9ec27` |
| `$HOME/.local/bin/goose` | al momento del controllo non esiste |
| glob cache `.deb` | il comando `ls .../goose*.deb` non ha prodotto un inventario: zsh ha interrotto l'espansione con `no matches found`; non concludere ancora che la cache sia vuota |

La cronologia completa in `Kai + Goose - Parte 1.md` consente di precisare la ricostruzione precedente e correggere una sua ambiguità:

- In una fase successiva ai tentativi con la build community, l'utente ha effettivamente verificato `which goose` in `$HOME/.local/bin/goose` e `goose --version` = `1.56.0`.
- Nella stessa fase `which -a goose` ha mostrato **due eseguibili contemporaneamente**: prima `$HOME/.local/bin/goose`, poi `$PREFIX/bin/goose`.
- Il file in `$HOME/.local/bin/goose`, allora effettivamente eseguito, era ELF AArch64 **statically linked** con BuildID SHA-1 `13bc58959f89436259c16c0bf7238c74e1ac5a38`. La conversazione lo collegava alla build community scaricata per Termux; l'identità esatta del payload non è però certificata da checksum upstream.
- Il file in `$PREFIX/bin/goose` è il secondo eseguibile, distinto. Al controllo attuale è dinamico e ha dimensione/hash/timestamp riportati nella tabella. Non è stato fornito un suo `--version` diretto in questa sessione.
- L'utente ha successivamente segnalato che il binario statico in `~/.local/bin` causava problemi di risoluzione DNS su Termux; il suggerimento fu di preferire il binario dinamico in `$PREFIX/bin`. Il successivo stato corrente conferma che `~/.local/bin/goose` non è più presente e che la shell risolve il percorso dinamico in `$PREFIX/bin/goose`.

Questi elementi rendono la sequenza più probabile: l'installer ufficiale aveva creato inizialmente una copia in `~/.local/bin`; in una fase successiva coesisteva una build statica community in quel percorso e un secondo binario dinamico in `$PREFIX/bin`; oggi la copia in `~/.local/bin` non esiste più. La provenienza del binario dinamico resta da stabilire. Il timestamp del filesystem (28 agosto 2025) non è una prova affidabile della data di installazione o della release sorgente.

**Interpretazione:** il precedente resoconto che descriveva solo tentativi falliti di estrazione in `$TMPDIR` era incompleto: non aveva incorporato il successivo riscontro esplicito di Goose `1.56.0` in `~/.local/bin` e la presenza simultanea dei due percorsi. Ora sappiamo che la build statica in `~/.local/bin` è stata effettivamente eseguita in una fase storica, ma non possiamo attribuirle il file dinamico attuale in `$PREFIX/bin`. Il fallimento MD5 di `dpkg -V` continua a dimostrare che quest'ultimo non corrisponde al checksum atteso dal pacchetto Termux installato.

**Prossimi controlli read-only, senza alterare file:**

1. Per evitare il glob non compatibile con zsh, usare:
   ```bash
   find "$PREFIX/var/cache/apt/archives" -maxdepth 1 -type f -name 'goose*.deb' -print
   ```
2. Acquisire metadati/hash del binario corrente e dell'eventuale archivio community ancora presente, senza eseguirlo o sostituirlo.
3. Se esiste il pacchetto `.deb`, ispezionarne soltanto metadati e checksum del payload (estrazione in directory temporanea solo dopo aver verificato spazio/percorso e senza installare).
4. Verificare release/tag e checksum pubblicati dal progetto community per confrontare la build statica storica; non assumere che coincida con il binario dinamico corrente.
5. Evitare ancora `pkg upgrade`, aggiornamenti del pacchetto `goose`, `goose update`, reinstallazioni, copie o rimozioni. Nessuna modifica runtime è stata autorizzata o eseguita.

### Esito del settimo preflight: cache APT non presente e conferma delle directory Goose (28 novembre 2026)

L'utente ha eseguito ulteriori controlli locali di sola lettura:

| Controllo | Risultato |
|---|---|
| `find "$PREFIX/var/cache/apt/archives" -maxdepth 1 -type f -name 'goose*.deb' -print` | `find: ‘/data/data/com.termux/files/usr/var/cache/apt/archives’: No such file or directory` |
| `goose info` — versione | `1.6.0` |
| Configurazione Goose | `$HOME/.config/goose/config.yaml` |
| Directory sessioni | `$HOME/.local/share/goose/sessions` |
| Directory log | `$HOME/.local/state/goose/logs` |

L'assenza del percorso `$PREFIX/var/cache/apt/archives` significa che **quella directory di cache non esiste nel filesystem attuale**. Non significa che sia stata trovata una cache vuota e non dimostra che il pacchetto `.deb` non sia mai stato scaricato o che non esista in un'altra posizione. Il controllo precedente con il glob zsh non aveva risolto questa incertezza; il nuovo risultato restringe soltanto il fatto accertato al percorso esaminato.

`goose info` conferma nuovamente che il comando attualmente risolto è una CLI Goose AI versione `1.6.0` e identifica le directory effettivamente utilizzate dal profilo personale. Questo rafforza la distinzione tra il programma eseguito dalla shell e il pacchetto Termux chiamato `goose`, i cui metadati APT indicano Pressly Goose. Non prova ancora la provenienza del binario, né che il file attuale sia una specifica build upstream/community.

**Implicazioni per il gate TAB:**
- Il profilo personale è localizzato in percorsi standard sotto `$HOME`; non è ancora stato creato né verificato un profilo TAB separato.
- Non copiare, pubblicare o allegare `config.yaml`, sessioni o log: possono contenere configurazioni di provider, prompt, dati operativi o altri elementi sensibili. Per l'inventario sono sufficienti i percorsi e i nomi, non i contenuti.
- L'assenza della cache APT nel percorso indicato impedisce il confronto locale del payload tramite quel percorso. Non improvvisare reinstallazioni o download sostitutivi per ricostruire la provenienza.
- Restano invariati il divieto precauzionale di aggiornare/reinstallare Goose o il pacchetto Termux e il blocco dell'invocazione automatica da TAB finché non è superato il gate di sicurezza.

**Prossimo controllo read-only facoltativo:** se si vuole continuare la ricostruzione della provenienza, cercare soltanto nomi e metadati di eventuali archivi `.deb` o archivi community in percorsi già noti (senza scansioni indiscriminate dell'intero storage), e verificare la ricetta/hash pubblicati dal progetto che ha distribuito la build. Se non esistono artefatti verificabili, registrare la provenienza come non determinabile con le evidenze disponibili.

Nessun aggiornamento, installazione, copia, rimozione, modifica di configurazione o invocazione di task Goose è stato eseguito o autorizzato.


### Esito dell'ottavo preflight: individuazione del percorso APT effettivo (28 novembre 2026)

L'utente ha fornito l'output di `apt-config dump`:

```
Dir::Cache "data/data/com.termux/cache/apt";
Dir::Cache::archives "archives/";
Dir::Cache::srcpkgcache "srcpkgcache.bin";
Dir::Cache::pkgcache "pkgcache.bin";
```

Questo corregge l'ipotesi del controllo precedente: la cache APT non è configurata sotto `$PREFIX/var/cache/apt`, ma sotto il percorso Termux indicato dalla configurazione APT, normalmente risolto rispetto alla root dell'ambiente come `/data/data/com.termux/cache/apt`; la sottodirectory degli archivi è `archives/`. Il precedente errore di `find` riguardava quindi il percorso sbagliato e **non** dimostra che la cache APT effettiva sia assente.

L'utente ha inoltre eseguito una ricerca sotto `$HOME`, limitata a profondità 4, per i nomi `goose*.deb` e `goose-termux-aarch64.tar.bz2`. Nell'output condiviso non compaiono risultati. Questo consente soltanto di dire che la ricerca così delimitata non ha mostrato corrispondenze; non esclude archivi in percorsi più profondi, fuori da `$HOME` o con nomi differenti.

**Prossimo controllo read-only mirato:** interrogare il percorso ricavato da APT, senza creare directory né modificare file:

```bash
find /data/data/com.termux/cache/apt/archives -maxdepth 1 -type f -name 'goose*.deb' -print
```

Se il percorso esiste e restituisce un archivio, il passo successivo sarà esaminarne metadati e checksum del payload senza installarlo. Se non esiste, registrare il risultato limitatamente a quel percorso. Nessun aggiornamento, installazione, copia, rimozione o invocazione di Goose è stato eseguito o autorizzato.


### Esito del nono preflight: ricerca mirata nella cache APT effettiva (28 novembre 2026)

L'utente ha verificato il percorso ricavato da `apt-config dump`:

| Controllo | Risultato |
|---|---|
| Directory `/data/data/com.termux/cache/apt/archives/` | esiste; contiene la sottodirectory/voce `archives` |
| `find /data/data/com.termux/cache/apt/archives -maxdepth 1 -type f -name 'goose*.deb' -print` | nessun risultato |

La ricerca è stata eseguita sul percorso APT effettivo individuato nel preflight precedente e non ha mostrato file regolari denominati `goose*.deb` direttamente al suo primo livello. Il risultato non dimostra che non esistano pacchetti in sottodirectory, in altre cache, in altri percorsi o con nomi diversi; non dimostra neppure che il pacchetto non sia mai stato scaricato. Per questa verifica circoscritta, tuttavia, non è disponibile un archivio `.deb` da usare per confrontare il payload con il binario corrente.

**Stato della ricostruzione:** le ricerche già effettuate sotto `$HOME` (profondità massima 4, nomi `goose*.deb` e `goose-termux-aarch64.tar.bz2`) e nella directory di primo livello della cache APT effettiva non hanno restituito artefatti. La provenienza del binario dinamico in `$PREFIX/bin/goose` resta non determinata con le evidenze disponibili. Il mismatch MD5 segnalato da `dpkg -V goose` rimane un fatto distinto e confermato: il file attuale non coincide con il checksum registrato nel database dpkg.

Non ampliare automaticamente la ricerca a tutto lo storage e non scaricare o reinstallare pacchetti per ricostruire la provenienza. Un eventuale ulteriore controllo dovrà essere mirato a un artefatto o a una fonte di distribuzione identificata. Restano vietati aggiornamenti, reinstallazioni, copie, rimozioni e invocazioni Goose senza autorizzazione esplicita separata.

Nessun intervento sul runtime Termux è stato eseguito o autorizzato.


### Esito del decimo preflight: individuazione di due root Goose nella home (28 novembre 2026)

L'utente ha fornito un inventario read-only di `$HOME/goose-local` e `$HOME/goose-xdg`, limitato a tipo, dimensione e percorso degli elementi fino a profondità 3. Non sono stati letti i contenuti dei file.

| Percorso | Elementi osservati |
|---|---|
| `$HOME/goose-local` | directory `config/`, `config/custom_providers/` con `kai_router.json` (282 byte), `config/config.yaml` (554 byte), directory `data/` |
| `$HOME/goose-xdg` | directory `goose/`, `goose/config.yaml` (554 byte), `goose/custom_providers/kai_router.json` (282 byte), `goose/secrets.yaml` (154 byte), `goose/history.txt` (839 byte) |

Le due strutture sono compatibili con due root/configurazioni Goose distinte: una con layout `config/` e `data/`, l'altra con un albero `goose/` che include configurazione, provider personalizzato, secrets e history. La sola struttura non dimostra quale variabile d'ambiente o versione della CLI abbia creato o utilizzato ciascuna directory, né se siano profili attivi, copie o residui storici. Le dimensioni identiche dei due `config.yaml` e dei due `kai_router.json` non dimostrano che i contenuti siano uguali.

Le directory risultano modificate rispettivamente il 18 novembre 2026 alle 20:58 e alle 21:20, secondo il listing condiviso. Questi timestamp sono metadati filesystem e non stabiliscono la data di installazione o la provenienza del binario.

**Protezione dei dati:** `goose-xdg/goose/secrets.yaml` è potenzialmente sensibile; non leggerlo, stamparlo, copiarlo o inserirlo nel repository. La stessa cautela vale per i contenuti dei file di configurazione, provider e history, che non sono necessari per l'inventario corrente.

**Prossimo controllo read-only proposto:** verificare soltanto i metadati dei percorsi (variabili `GOOSE_PATH_ROOT`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME` e `XDG_STATE_HOME` limitatamente ai valori dei percorsi, senza dump dell'ambiente completo) e l'eventuale presenza di eseguibili sotto queste due root. Non eseguire i binari trovati e non leggere i file di configurazione o secrets. Lo scopo è capire se queste directory siano state predisposte come profili separati e se contengano artefatti utili alla ricostruzione, senza alterare lo stato attuale.

Nessun file locale è stato modificato e nessuna operazione Goose è stata eseguita o autorizzata.


### Esito dell'undicesimo preflight: variabili non esportate e assenza di eseguibili nelle root (28 novembre 2026)

L'utente ha eseguito un controllo read-only delle variabili `GOOSE_PATH_ROOT`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME` e `XDG_STATE_HOME` nella shell interattiva: nessuna ha restituito un valore. La ricerca di file regolari eseguibili (`-type f -perm -111`) sotto `$HOME/goose-local` e `$HOME/goose-xdg`, fino a profondità 4, non ha restituito risultati. Questo conferma che le due directory inventariate non contengono eseguibili con quei criteri; non dice nulla sui wrapper/script conservati altrove né sui valori d'ambiente impostati soltanto all'interno di un wrapper.

L'utente riferisce inoltre che i due profili sono attivati rispettivamente tramite `goose session` e tramite il comando `kai`, ma nell'output condiviso non specifica quale directory corrisponda a ciascun comando. La cronologia disponibile documenta che `GOOSE_PATH_ROOT=$HOME/goose-local` non modificava il percorso di configurazione rilevato da `goose info`, mentre `XDG_CONFIG_HOME=$HOME/goose-xdg` selezionava `$HOME/goose-xdg/goose/config.yaml`. La stessa cronologia mostra che `kai` invocava `goose-auto.sh` e che `goose-auto.sh` era stato copiato da `goose-local.sh` dopo la riscrittura di quest'ultimo con `XDG_CONFIG_HOME="$HOME/goose-xdg"`. Questo suggerisce che `kai` utilizzasse `goose-xdg`, ma va considerato un riscontro storico e non una verifica dello stato attuale del wrapper. Non attribuire `goose-local` a `goose session` senza verificare il wrapper/comando effettivo: il precedente tentativo con `GOOSE_PATH_ROOT` risultava inefficace.

**Prossimo controllo mirato:** leggere soltanto il contenuto degli script wrapper `~/kai-ecosystem/scripts/kai.sh`, `goose-auto.sh`, `goose-local.sh` e l'eventuale configurazione alias relativa a `kai`; non leggere i file `config.yaml`, `secrets.yaml`, history o log. Per il comando `goose session`, verificare se si tratta del binario diretto o di un alias/funzione che imposta variabili. Redigere prima di condividere l'output eventuali valori di credenziali o argomenti sensibili. Nessuna modifica runtime è stata eseguita o autorizzata.


### Esito del dodicesimo preflight: verifica dei wrapper `kai` e Goose (28 novembre 2026)

L'utente ha condiviso i contenuti di tre script e la definizione dell'alias `kai`:

- `~/.zshrc` riga 529: `alias kai='/data/data/com.termux/files/home/kai-ecosystem/scripts/kai.sh'`.
- `kai.sh`: acquisisce `termux-wake-lock` se disponibile; verifica `localhost:8080/status` e, se necessario, avvia `router-start.sh`; senza argomenti esegue `goose-auto.sh session`, altrimenti esegue `goose-auto.sh run -t "$*"`.
- `goose-auto.sh`: imposta `XDG_CONFIG_HOME="$HOME/goose-xdg"`, `GOOSE_PROVIDER=kai_router`, `GOOSE_MODEL=kai-router`, `GOOSE_ENABLE_ROUTER=false`, `GOOSE_MODE=auto`, `GOOSE_CONTEXT_STRATEGY=summarize` e `KAI_ROUTER_KEY` (valore non riportato nel documento), poi esegue `goose` con gli argomenti ricevuti.
- `goose-local.sh`: nel contenuto condiviso imposta esattamente le stesse variabili e lo stesso `XDG_CONFIG_HOME="$HOME/goose-xdg"`, quindi esegue anch'esso `goose`.

**Conclusioni supportate:** il comando `kai` usa il profilo `goose-xdg` sia per avviare una sessione sia per eseguire un task. Anche `goose-local.sh`, per come è attualmente scritto nel contenuto condiviso, usa `goose-xdg`, non `goose-local`. Nessuno dei due wrapper mostrati imposta `GOOSE_PATH_ROOT`. Il valore di `KAI_ROUTER_KEY` è stato intenzionalmente omesso e non viene registrato.

Questo corregge e precisa l'ipotesi del preflight precedente: non è corretto attribuire automaticamente la directory `$HOME/goose-local` al comando diretto `goose session`. L'utente riferisce che i due profili sono associati ai comandi `goose session` e `kai`, ma gli script forniti dimostrano soltanto che `kai` seleziona `goose-xdg`; non dimostrano quale meccanismo selezioni `goose-local` per il comando diretto. Inoltre, il controllo delle variabili nella shell interattiva (nessun valore) non contraddice i wrapper: questi impostano le variabili inline soltanto per il processo `goose` avviato tramite `exec`.

**Prossimo controllo read-only:** verificare la risoluzione della shell per `goose` (`type -a goose`, `command -V goose`) e acquisire l'output non sensibile di `goose info` eseguito direttamente, senza avviare `goose session`. Se necessario, controllare soltanto alias/funzioni e script che precedono il binario nel `PATH`; non leggere configurazioni, `secrets.yaml`, history o log. Lo scopo è identificare il meccanismo che l'utente associa a `goose-local` senza avviare una sessione o modificare lo stato.

Nessun wrapper, alias, profilo, file locale o servizio è stato modificato; nessun processo Goose è stato avviato.


### Esito del tredicesimo preflight: risoluzione CLI e profili effettivi (28 novembre 2026)

L'utente ha verificato la risoluzione del comando e interrogato **goose info** direttamente dalla shell, senza avviare una sessione:

| Controllo | Risultato |
|---|---|
| **type -a goose** | un solo risultato: **/data/data/com.termux/files/usr/bin/goose** |
| **command -V goose** | **goose** risolve allo stesso binario in **$PREFIX/bin** |
| **goose info** — versione | **1.6.0** |
| **goose info** — config | **$HOME/.config/goose/config.yaml** |
| **goose info** — sessions | **$HOME/.local/share/goose/sessions** |
| **goose info** — logs | **$HOME/.local/state/goose/logs** |

L'output dimostra che l'invocazione diretta della CLI, nell'ambiente interattivo corrente, usa il percorso di configurazione predefinito **$HOME/.config/goose/config.yaml**. Non dimostra che **$HOME/goose-local** sia attivo: nessun wrapper o variabile osservata finora seleziona quella directory, e il precedente tentativo con **GOOSE_PATH_ROOT** non aveva modificato il percorso mostrato da **goose info**.

Per il comando **kai**, invece, la catena è dimostrata dagli script condivisi: alias **kai** → **kai.sh** → **goose-auto.sh** → **exec goose**, con **XDG_CONFIG_HOME="$HOME/goose-xdg"** e provider **kai_router**. Di conseguenza il profilo Kai usa **$HOME/goose-xdg/goose/** (incluso il suo **config.yaml** e il file **secrets.yaml**, che resta fuori dalla documentazione e non va condiviso).

La descrizione iniziale dell'utente — secondo cui un profilo si attiva con **goose session** e l'altro con **kai** — va quindi precisata: l'output di **goose info** è stato acquisito senza variabili XDG e mostra **$HOME/.config/goose**, non **$HOME/goose-local**. È possibile che **goose-local** sia una root storica, un profilo predisposto ma non selezionato dal comando diretto, oppure venga selezionato da un meccanismo non ancora individuato. Non scegliere tra queste ipotesi senza ulteriori evidenze.

**Mappa attualmente supportata:**

- **goose** diretto (e quindi **goose session** se invocato direttamente senza wrapper): profilo predefinito **$HOME/.config/goose**.
- **kai**: profilo XDG **$HOME/goose-xdg/goose**, con provider **kai_router**.
- **goose-local.sh**: nel contenuto condiviso imposta anch'esso **XDG_CONFIG_HOME="$HOME/goose-xdg"**; non seleziona la directory **$HOME/goose-local**.
- **$HOME/goose-local**: presenza e struttura confermate, ma utilizzo attuale non dimostrato.

Le variabili Goose/XDG risultavano vuote nella shell interattiva; ciò è coerente con il wrapper Kai, che le imposta inline soltanto per il processo avviato. La ricerca di eseguibili sotto **goose-local** e **goose-xdg** non aveva restituito file eseguibili. Non sono stati letti i contenuti di configurazioni, provider, secrets o history.

**Prossimo controllo facoltativo, solo se si vuole identificare l'origine di goose-local:** cercare nei soli script di avvio e nei file di configurazione della shell riferimenti letterali a **goose-local** o **GOOSE_PATH_ROOT**, senza stampare configurazioni Goose, segreti o history. Non è necessario per usare o documentare i due percorsi già verificati.

Nessun file locale, wrapper, profilo, servizio o processo è stato modificato; non è stata avviata una sessione Goose.


### Verifica CLI ripetuta e consolidamento delle evidenze (3 dicembre 2026)

L'utente ha nuovamente eseguito, in sola lettura, `/data/data/com.termux/files/usr/bin/goose --version` e `--help`. L'esito conferma la versione CLI **1.6.0** già registrata nel tredicesimo preflight e mostra i sottocomandi: `configure`, `info`, `mcp`, `session`, `project`, `projects`, `run`, `recipe`, `schedule`, `update`, `bench`, `web`, `help`. Non è stata avviata una sessione né eseguito un task.

Questi due controlli erano già stati svolti e documentati: non vanno richiesti nuovamente come prossimo passo. Il percorso assoluto e la risoluzione univoca del binario sono già documentati nell'esito del tredicesimo preflight (28 novembre 2026). L'inventario read-only delle estensioni, svolto il 28 novembre, aveva rilevato `autovisualiser enabled=true` e **`developer enabled=true`**. Quest'ultimo dato è il finding di sicurezza rilevante: il profilo personale non va usato per task remoti TAB. L'inventario delle estensioni è storico e non prova eventuali cambiamenti successivi della configurazione; non si devono leggere o condividere i contenuti dei file di configurazione o dei segreti.

**Stato:** versione e help CLI riconfermati il 3 dicembre; percorso già verificato; nomi/flag delle estensioni già inventariati il 28 novembre. Nessuna modifica runtime o configurazione è stata effettuata.


### Ricostruzione della provenienza del binario Termux (3 dicembre 2026)

La rilettura della cronologia allegata `Kai + Goose - Parte 1.md` consente di precisare la discrepanza dpkg, pur senza certificare crittograficamente il file attualmente installato.

**Catena storica documentata:**

1. L'utente scaricò l'asset `https://github.com/shawn111/goose/releases/download/termux/goose-termux-aarch64.tar.bz2` (download riportato: 27,93 MB). La cronologia mostra tentativi iniziali di estrazione/movimento falliti a causa di una directory sorgente `~/goose` omonima; seguì un tentativo corretto di estrazione in una directory temporanea Termux.
2. Successivamente `which -a goose` mostrò due installazioni: `$HOME/.local/bin/goose` e `$PREFIX/bin/goose`. La prima risultava statica e riportava versione `1.56.0`; la seconda risultava ELF AArch64 dinamico per Android e `$PREFIX/bin/goose --version` restituiva `1.6.0`.
3. Il preflight successivo del 28 novembre/3 dicembre rilevò la risoluzione diretta su `$PREFIX/bin/goose`, l'associazione dpkg del path al pacchetto Termux `goose` (Pressly Goose, versione installata `3.29.0-1`) e `dpkg -V goose` con mismatch MD5 sul file.

**Interpretazione più probabile:** il binario AI dinamico attualmente presente nel path dichiarato da dpkg è il payload della build Termux non ufficiale pubblicata da `shawn111`, collocato manualmente in un path che il pacchetto Termux `goose` dichiara di possedere. Questo spiega coerentemente perché `dpkg -S` associ il path al pacchetto Pressly mentre il comando restituisce la versione Goose AI `1.6.0`, e perché il checksum non corrisponda al database dpkg.

**Limite probatorio:** la cronologia documenta il download e la successiva presenza del binario dinamico, ma non conserva un hash dell'asset scaricato né una verifica crittografica del file corrente contro quell'asset. La corrispondenza esatta dei byte non è quindi dimostrata; non si può escludere una successiva sostituzione. La provenienza è ricostruita con elevata plausibilità storica, non attestata con una chain of custody verificabile.

Le fonti pubbliche corroborano la classificazione dell'asset:
- [Termux issue #25820](https://github.com/termux/termux-packages/issues/25820): shawn111 descrive esplicitamente l'asset come propria build non ufficiale; nel commento del 5 febbraio 2026 dichiara di non seguire Goose da tempo e segnala limiti della build.
- [Goose upstream issue #6592](https://github.com/aaif-goose/goose/issues/6592): il 14 maggio 2026 un maintainer conferma che il progetto non aggiungeva un target Android `aarch64-linux-android` alla pipeline ufficiale e rimanda alle istruzioni di build Termux o alla build non ufficiale.
- [Goose upstream issue #3108](https://github.com/aaif-goose/goose/issues/3108): documenta i problemi del binario/download ufficiale su Termux e i tentativi community di build.

**Decisione operativa:** la provenienza storica è ora identificata come build community non ufficiale, ma l'asset non è autenticato rispetto al file corrente e la build risulta non mantenuta/obsoleta secondo il suo autore. Non usarla per il test sintetico Goose né per task TAB. Non eseguire `pkg upgrade`, reinstallazioni, `goose update`, sostituzioni o rimozioni: il path è condiviso con il pacchetto Pressly e un aggiornamento potrebbe sovrascrivere il binario. Il gate resta chiuso. Un futuro test richiede prima una build corrente con provenienza verificabile e un profilo TAB dedicato; qualsiasi sostituzione sul dispositivo richiede un piano e autorizzazione runtime separati.

Nessun comando sul dispositivo, aggiornamento, installazione, modifica runtime o invocazione Goose è stato eseguito in questa verifica.


### Confronto binario installato con archivio locale originale — 3 dicembre 2026

L'utente ha confrontato in sola lettura lo SHA-256 di `$PREFIX/bin/goose` con quello del membro `goose` estratto in streaming da `~/goose-termux.tar.bz2`. I digest **coincidono**. Il file installato è quindi byte-per-byte identico al payload presente nell'archivio locale conservato.

Questo dimostra l'identità rispetto all'archivio locale, ma non autentica la release: non è stata verificata una firma digitale né confrontato l'hash con un digest pubblicato da una fonte indipendente. La cronologia collega l'archivio alla build community non ufficiale di shawn111.

La provenienza del binario è ora confermata rispetto all'archivio conservato; restano i limiti di manutenzione e ufficialità già documentati e la sovrapposizione del path con il pacchetto Pressly. Il confronto non ha invocato Goose né modificato il dispositivo.


## Addendum — profilo temporaneo Goose per TAB (5 dicembre 2026)

La branch `feat/tab-goose-isolated-profile-20261205` aggiunge al preflight e al percorso executor un profilo temporaneo distinto dalla configurazione personale:

- `GOOSE_PATH_ROOT` punta a una directory temporanea privata creata sotto la HOME Termux validata. Goose v1.60.2 usa questa variabile per spostare config, data, state, plugin e agent directories sotto la root temporanea; il comportamento è verificato in [paths.rs upstream](https://github.com/aaif-goose/goose/blob/v1.60.2/crates/goose/src/config/paths.rs).
- `HOME`, XDG config/data/cache/state/runtime e `TMPDIR` sono impostati a percorsi temporanei. L'ambiente è allowlist e non eredita variabili provider, credenziali o `GOOSE_ADDITIONAL_CONFIG_FILES`.
- Il profilo genera un file Goose temporaneo con tutte le platform extensions note esplicitamente disabilitate, incluse Developer, Extension Manager, Summon e Top Of Mind. La configurazione è limitata al profilo temporaneo e viene rimossa a fine processo.
- `GOOSE_DISABLE_KEYRING=true`, `GOOSE_TELEMETRY_ENABLED=false` e `GOOSE_MODE=approve` sono impostati nell'ambiente del processo.
- La configurazione di sistema `/etc/goose/config.yaml` non viene letta: se presente, il preflight rifiuta il profilo perché Goose la unirebbe comunque al file utente. Anche l'impossibilità di verificarne l'assenza produce un rifiuto.

Questo è un **profilo di preflight/smoke test senza estensioni**, non il profilo operativo TAB definitivo: non importa provider o credenziali personali e Developer è disabilitata, quindi non può modificare la workspace. Per una prova end-to-end occorre predisporre un provider sintetico esplicito, preferibilmente mock su loopback, e verificare separatamente il contratto di configurazione. Il profilo non costituisce una sandbox OS: Goose resta nello stesso Android UID e il controllo non isola filesystem, processi o rete a livello kernel.

Il gate di esecuzione resta chiuso e `GOOSE_EXECUTION_GATE_PASSED = False`; nessuna invocazione Goose, modifica runtime o deployment è stata effettuata.


### Binario v1.60.2 in staging senza sostituzione del pacchetto Termux — 5 dicembre 2026

L'adapter consente ora di puntare direttamente al candidato verificato in `$HOME/goose-official-staging-v1.60.2-retry/payload/goose`, senza copiarlo in `$PREFIX/bin`. L'eccezione è limitata a quel percorso esatto e richiede directory reali/user-owned/non scrivibili da gruppo o altri, file eseguibile regolare e SHA-256 `2b55d8166292bdb5ffa2f389f9e6e2fc4d9fde903892ade060088906aad71761`; il controllo del digest è streaming e rifiuta file oltre 200 MiB.

La scelta evita la collisione documentata tra il path `$PREFIX/bin/goose` e il pacchetto Termux Pressly Goose. Il controllo non installa, non sostituisce e non esegue il binario. Il preflight accetta solo la CLI v1.60.2 perché il contratto `GOOSE_PATH_ROOT` e la configurazione delle estensioni sono stati verificati su quel tag. Il gate resta chiuso.

## Addendum — preflight metadata-only distinto dall'esecuzione (5 dicembre 2026)

L'adapter espone ora un entrypoint separato per i soli metadati della CLI:

```bash
python -m coordination.worker.goose_metadata_preflight --goose-bin "$HOME/goose-official-staging-v1.60.2-retry/payload/goose"
```

L'entrypoint consente esclusivamente `--version` e, solo se la versione è esattamente v1.60.2, `run --help`. L'eseguibile deve essere quello staged e hash-pinned; vengono mantenuti il profilo temporaneo, l'ambiente allowlist e i controlli sul config di sistema. Non vengono caricati provider, task o prompt e non viene creato un trasporto Git.

Il metodo interno `_probe` rifiuta ogni argv diversa dalle due tuple esatte prima di invocare `subprocess.Popen`. Il percorso di esecuzione resta separato: `preflight_goose()` ed `execute_goose()` richiedono ancora `require_goose_execution_gate()`; `GOOSE_EXECUTION_GATE_PASSED` resta `False`.

Questo preflight verifica soltanto che la CLI pinned risponda ai due comandi informativi. Non dimostra isolamento OS, compatibilità completa, capacità di eseguire task o sicurezza del runtime. Nessun comando Goose è stato eseguito durante sviluppo o CI.
