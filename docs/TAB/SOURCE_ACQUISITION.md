# TAB — acquisizione controllata di sorgenti esterni

**Stato:** IMPLEMENTED in PR #327 (squash merge `200536377dffe04da7ac90b4509a3c0917312515`); TESTED con exact-head CI #3651 e post-merge CI #3655 PASSED; VERIFIED su Termux il 28 dicembre 2026.

## Scopo e perimetro

tab.source.acquire.v1 è una capability locale, manuale e foreground per acquisire un sorgente pubblico esplicitamente registrato nel catalogo locale. La prima e unica destinazione ammessa è Mercury Agent v1.5.7.

Non è un downloader generico, non è un dispatcher e non accetta URL, owner/repository, tag, SHA, percorsi o parametri Git forniti da GitHub o dall'operatore. Per aggiungere un'altra destinazione occorre una modifica revisionata del catalogo locale.

## Pin immutabili della prima destinazione

| Campo | Valore |
|---|---|
| Repository | cosmicstack-labs/mercury-agent |
| Repository ID | 1215974868 |
| Tag | v1.5.7 |
| Annotated tag object | a298c68e6d15289287938995cf46f2fceffb1ebf |
| Commit | 1c583868048e1c200630c69be36fca48139d56cd |
| Tree | b2bd11392e499c4fe0264d49e9640937862de543 |

Il tag risulta **unsigned** secondo la verifica GitHub del 28 dicembre 2026. La capability confronta comunque l'identità dell'oggetto tag, del commit e del tree con i pin immutabili inclusi nel codice locale. Il pin impedisce di seguire silenziosamente un tag spostato, ma non equivale a una firma crittografica dell'autore.

La ricognizione del tree GitHub ha contato 3.014 entry, 2.694 file e 63.278.030 byte di contenuto; il massimo blob era inferiore a 5 MiB. Questi sono dati della revisione fissata, non limiti generali del downloader.

## Flusso locale

Comando locale eseguito e verificato su Termux dopo l'integrazione della PR #327:

    python -m coordination.worker.source_acquire_cli --target mercury-agent-v1.5.7

La CLI:
1. rifiuta input non interattivo e richiede stdin TTY;
2. mostra repository, tag, tag object, commit, tree, limiti ed effetti;
3. richiede la stringa esatta ACQUIRE mercury-agent-v1.5.7;
4. carica e verifica il Git locale tramite la configurazione trusted già esistente;
5. esegue un singolo GitHub API GET anonimo, senza proxy o redirect, e verifica repository ID, nome completo e stato pubblico/non archiviato;
6. controlla lo spazio libero prima di creare una staging claim privata e sincronizzata su disco;
7. scarica esclusivamente il tag fissato via HTTPS da github.com, con redirect disabilitati;
8. verifica tag object, commit e tree;
9. legge l'elenco Git degli oggetti e controlla percorsi, modalità e dimensioni;
10. verifica indipendentemente lo SHA-1 Git di ogni blob e materializza solo blob regolari in file privati non eseguibili;
11. sincronizza file e directory, pubblica il manifest sanitizzato e rinomina atomicamente la staging directory.

Destinazione derivata localmente:

    $HOME/.local/share/termoose/tab/sources/mercury-agent-v1.5.7-1c583868048e/

Contiene il bare repository Git, la directory source/ con i file e manifest.json. I file vengono creati con mode 0600, le directory con 0700. L'output CLI non mostra percorsi assoluti.

## Limiti applicati

- Un solo target locale; repository ID, URL HTTPS, tag object SHA, commit SHA e tree SHA non sono parametri della CLI.
- 10.000 entry complessive; 5.000 file.
- Profondità path massima 32 e path massimo 1.024 byte.
- 5 MiB per file; 80 MiB totali.
- 128 MiB massimi per singolo file scritto da Git; 120 secondi CPU e 150 secondi wall-clock per operazione Git.
- Richiesto spazio libero sufficiente a coprire il massimo pack, il massimo tree materializzato e una riserva residua di 256 MiB.
- Sono ammessi solo Git blob regolari 100644 e 100755; symlink, submodule, path traversal, path non UTF-8 e componenti .git sono rifiutati.
- I bit eseguibili del sorgente non vengono conservati: tutti i file materializzati sono 0600.
- Hook e template Git disabilitati, config Git globale/sistema esclusa, credential helper vuoto, protocollo limitato a HTTPS, TLS verificato, redirect e prompt credenziali disabilitati. Il GET API usa un opener senza proxy ambientali e senza redirect.
- Nessun token, credenziale, POST/PATCH/DELETE GitHub, script, hook, filtro, test, build o codice Mercury viene eseguito.

## Claim, retry e recovery

La directory .staging-mercury-agent-v1.5.7 viene creata in modo esclusivo prima dell'accesso di rete. Se l'operazione viene interrotta o fallisce, la claim resta presente. Le invocazioni successive si fermano: non riprendono, non sovrascrivono e non ripetono automaticamente il fetch. Un operatore deve ispezionare la staging claim e decidere separatamente come recuperarla; nessuna pulizia automatica viene eseguita.

Una destinazione finale già presente blocca ogni sovrascrittura. La capability non è inserita nella sequenza grantable PR V1-A/V1-B e rimane dispatch_enabled=False: la sua unica modalità d'uso prevista è il comando locale foreground con conferma TTY esatta. Nessuna richiesta remota può avviarla.

## Evidenza Termux — 28 dicembre 2026

La CLI ha restituito schema TAB-source-acquire-v1 e status completed per il target fissato. La verifica indipendente read-only del workspace ha confermato:
- repository ID, tag object, commit e tree coincidenti con i pin locali;
- 2.694 file regolari, 63.278.030 byte e 320 directory;
- zero symlink, zero modalità inattese e zero file con bit eseguibile;
- manifest e permessi privati coerenti con il contratto di acquisizione;
- credentials=none, execution=none, github_mutations=none.

Il bare repository e la sorgente sono stati acquisiti, ma Mercury non è stato installato, avviato o eseguito. Il tag v1.5.7 resta unsigned: i pin proteggono dall'uso di oggetti diversi, non autenticano l'identità dell'autore. La capability resta foreground TTY, non grantable nel ledger PR e dispatch_enabled=false.

## Ispezione locale read-only — `tab.source.inspect.v1`

La capability `tab.source.inspect.v1` aggiunge una verifica ripetibile del sorgente già acquisito, senza ripetere il download e senza richiedere conferma TTY perché non effettua mutazioni.

Comando:

    python -m coordination.worker.source_inspect_cli --target mercury-agent-v1.5.7

L'operazione:
- usa esclusivamente il target e la destinazione deterministici del catalogo locale;
- legge il manifest e verifica tutti i pin;
- interroga soltanto il bare repository Git già acquisito, senza rete;
- ricostruisce l'inventario bounded dal tree Git e confronta percorsi, directory e conteggi;
- verifica owner/mode privati, file regolari, assenza di symlink/hardlink e SHA-1 Git di ogni blob materializzato;
- rifiuta staging claim incompleta, file mancanti/extra, manifest alterato e contenuti modificati;
- restituisce un report sanitizzato senza path assoluti.

La capability è registrata come `tab.source.inspect.v1`, `implemented_readonly_local`, ma resta `grant_eligible=false` e `dispatch_enabled=false`: è invocabile soltanto dalla CLI locale esplicita. Non installa, configura o avvia Mercury. I test CI sono offline e non sostituiscono una nuova esecuzione su Termux.

## Valutazione installabilità Mercury su Termux — sorgente v1.5.7

L'ispezione del sorgente upstream fissato a commit `1c583868048e1c200630c69be36fca48139d56cd` ha chiarito che Mercury documenta esplicitamente Termux come piattaforma supportata, ma con il percorso npm, non con il binario Linux standalone.

Evidenze nel sorgente fissato:
- `website/docs/getting-started/platforms/termux.mdx`: prescrive Node.js 22+ via `nodejs-lts` e i pacchetti Termux `git`, `python`, `make`, `clang`, `pkg-config`; poi installazione npm globale. Il motivo dichiarato è glibc dei binari Linux contro Bionic di Termux.
- `package.json`: versione sorgente 1.5.7, `engines.node >=22`, controllo preinstall della versione Node e dipendenza nativa opzionale `better-sqlite3`.
- `src/utils/platform.ts`: riconosce esplicitamente `process.platform === "android"` e gli indicatori ambientali Termux.
- `apps/android/README.md`: l'app Android nativa è soltanto un client; si collega a un runtime Mercury su computer/server e non ospita il runtime.
- La guida Termux descrive `mercury start` e Termux:Boot/Termux:API per il background; `mercury service install` con systemd non è supportato e Android/OEM possono comunque terminare il processo.

**Conseguenza pratica:** non serve costruire un port Android da zero. Il candidato più semplice da valutare è l'installazione npm esatta, dopo aver verificato versione e integrità del pacchetto pubblicato, script lifecycle e dipendenze native. Il binario standalone Linux non va usato su Termux.

**Vincolo di sicurezza per l'automazione:** la documentazione upstream delle permission (website/docs/reference/permissions.mdx) dichiara che gli scheduled task Mercury girano sempre in Allow All, con filesystem e shell auto-approvati. Quindi Mercury Scheduler/Bots non devono diventare il dispatcher notturno di Segretar IA finché questa modalità non è stata valutata e confinata con prove specifiche. Il task scheduler primario deve restare TAB, con policy e grant locali.\n\n**Non ancora verificato/autorizzato:** disponibilità e integrità del tarball npm corrispondente al commit fissato; compilazione di `better-sqlite3` sul runtime Node effettivo del dispositivo; configurazione sicura di provider/permessi; avvio e persistenza background. Nessun pacchetto è stato installato e nessuna configurazione locale è stata modificata. L'eventuale installer TAB dovrà fissare la versione, verificare la provenienza npm e usare un profilo locale esplicito; non deve eseguire script di installazione arbitrari ricevuti da remoto.

## Cosa non dimostra

- Il superamento dei test offline/CI non prova il funzionamento su Android/Termux.
- L'acquisizione non installa né avvia Mercury, non configura provider, daemon, boot script, canali o permessi.
- Non crea una sandbox OS e non protegge da processi ostili con lo stesso UID.
- Il pin unsigned non certifica l'identità dell'autore.
- Non amplia l'allowlist del consumer PR-pinned e non abilita polling, dispatch, Goose o esecuzione remota.

La verifica Termux dell'acquisizione è completata. Restano separati e non verificati l'installazione, l'avvio, l'esecuzione e l'integrazione operativa di Mercury.
