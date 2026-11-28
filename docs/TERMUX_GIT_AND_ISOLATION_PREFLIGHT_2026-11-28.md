# Preflight Git e isolamento su Termux — 28 novembre 2026

## Perimetro

Raccolta di output forniti dall'utente da comandi di sola lettura eseguiti nella directory home di Termux. Questo documento fotografa soltanto l'ambiente e la directory corrente al momento del controllo; non è un inventario completo del dispositivo.

Nessun pacchetto è stato installato o aggiornato, nessuna configurazione è stata modificata, nessun servizio è stato avviato o arrestato e Goose non è stato invocato.

## Checkout Git e accesso GitHub

I comandi seguenti, eseguiti nella directory `~`, hanno restituito `fatal: not a git repository`:

- `git status --short --branch`
- `git branch -vv`
- `git fetch origin --prune`
- `git remote -v`

**Conclusione limitata:** la directory home corrente non è un checkout Git di Termoose e non contiene un repository Git in uno dei suoi parent rilevati da Git. Questo controllo non esclude un checkout in un'altra directory o su un altro filesystem.

`gh repo view FrancescoCognome/termoose` ha invece restituito correttamente il repository. L'accesso autenticato tramite GitHub CLI è quindi disponibile per la lettura dei metadati GitHub; non è ancora stato verificato un clone/fetch Git via HTTPS né la presenza di un checkout locale.

Non sono stati richiesti né condivisi token, file di credenziali o output di configurazioni Git.

## Piattaforma e identità del processo

| Campo | Risultato |
|---|---|
| Kernel | Linux `6.1.157-android14-11-o-g00d81d97d759`, AArch64 |
| Android release | `16` |
| Android SDK | `36` |
| Contesto | processo app Android non-root (`untrusted_app_27`) |

## Strumenti di isolamento rilevati

| Strumento | Esito |
|---|---|
| `bwrap` | non trovato nel PATH |
| `unshare` | presente in `$PREFIX/bin/unshare` |
| `nsjail` | non trovato nel PATH |
| `firejail` | non trovato nel PATH |
| `proot` | presente in `$PREFIX/bin/proot` |
| `proot-distro` | presente in `$PREFIX/bin/proot-distro` |
| `docker` / `podman` | non trovati nel PATH |

Pacchetti Termux riportati come installati:

- `proot-distro 5.10.2`
- `proot 5.1.107.100`
- `root-repo 2.4-2`
- `termux-tools 1.46.0+really1.45.0-1`

Le versioni aggiornabili mostrate da APT non sono state installate.

## Valutazione

1. La presenza dell'eseguibile `unshare` dimostra soltanto che il comando è disponibile. Non dimostra che il kernel e le policy Android consentano la creazione e l'uso dei namespace richiesti. Non sono stati eseguiti test di creazione namespace.
2. La presenza di PRoot e PRoot-Distro non dimostra un confinamento di sicurezza adeguato contro codice ostile eseguito con lo stesso UID Android. PRoot non è considerato, da solo, una sandbox OS per TAB.
3. Non è stato rilevato un runtime container o uno strumento sandbox dedicato tra quelli cercati.
4. Non è quindi dimostrato un confine OS che consenta a TAB di invocare automaticamente Goose su task remoti non attendibili.

**Decisione operativa invariata:** TAB resta Git-only; nessuna invocazione automatica di Goose. Il gate di sicurezza Goose resta aperto. L'uso locale esplicitamente supervisionato di Goose è distinto dall'autorizzazione a eseguire task remoti.

## Prossimi passi circoscritti

### Checkout repository

Prima di qualsiasi merge o test locale, individuare un checkout Termoose esistente. Se non esiste, crearne uno in una directory scelta dall'utente tramite GitHub CLI, senza sovrascrivere directory preesistenti. Poi verificare branch, working tree e remote prima di qualsiasi modifica.

### Verifica facoltativa di `unshare`

Un eventuale test successivo dovrà essere non mutativo e limitato alla creazione di un namespace utente/mount/network temporaneo, verificando il codice di uscita e la disponibilità effettiva delle feature. Non tentare escalation root, non modificare sysctl, permessi o policy Android e non installare strumenti. Anche un test riuscito non basta da solo: occorre dimostrare filesystem confinement, process control e network policy contro tentativi avversariali.

## Stato

- Checkout locale nella directory home: **non presente**.
- Accesso GitHub CLI al repository: **verificato**.
- Trasporto Git clone/fetch: **non verificato**.
- `unshare` disponibile: **sì**; capacità effettiva dei namespace: **non verificata**.
- Sandbox OS adeguata per task remoti Goose: **non dimostrata**.
- TAB → Goose automatico: **bloccato**.
- Modifiche runtime Termux: **nessuna**.
