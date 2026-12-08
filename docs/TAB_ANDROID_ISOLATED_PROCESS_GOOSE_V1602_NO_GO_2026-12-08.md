# TAB — decisione di fattibilità: Android isolatedProcess con Goose v1.60.2

**Data:** 8 dicembre 2026  
**Stato:** spike repository-only conclusa; **NO-GO per l'attuale Goose CLI**, nessun APK o test sul dispositivo.  
**Ambito:** mantenere Termux come coordinatore primario; non usare profili Android alternativi, PRoot, VM o runner remoti.

## Decisione

Non procedere con un companion APK che tenti semplicemente di avviare il binario Goose v1.60.2 esistente dentro un servizio `android:isolatedProcess=true`.

Il confine Android isolated-process è reale e più forte del same-UID attuale, ma il contratto di accesso del processo isolato è incompatibile con il modo in cui l'executor Termoose avvia Goose e con il trasporto HTTP attuale. Un wrapper Binder che passi soltanto file descriptor non risolve queste incompatibilità senza modificare o sostituire componenti sostanziali di Goose.

Questa è una decisione negativa sul **riuso dell'attuale binario e adapter**, non una prova che sia impossibile costruire in futuro un agente Android nativo con capability Binder.

## Evidenze dal repository

### 1. Avvio Goose dipendente da path Termux

`coordination/worker/goose_executor.py`:

- accetta il binario ufficiale soltanto da `$PREFIX/bin` oppure da `$HOME/goose-official-staging-v1.60.2-retry/payload/goose`;
- verifica ownership, permessi, tipo file e SHA-256;
- avvia il processo con `subprocess.Popen([str(binary), "run", ...])`;
- usa il path come eseguibile, non un file descriptor ricevuto via Binder.

Questi percorsi appartengono allo spazio dati privato dell'app Termux. Non sono un percorso eseguibile condiviso con un processo isolated appartenente a un altro APK.

### 2. Il dominio SELinux isolated_app non può aprire quei file

La policy AOSP Android 14 `private/isolated_app.te`:

- permette di usare file dell'app già aperti e ricevuti via Binder/local IPC;
- contiene un `neverallow` esplicito che vieta al processo isolated di aprire direttamente `app_data_file`, `privapp_data_file` e `sdk_sandbox_data_file`;
- consente l'uso di socket TCP/UDP già ricevuti via IPC, ma vieta la creazione di nuovi socket TCP/UDP;
- consente la creazione di socket AF_UNIX, non di socket TCP/UDP.

Fonte AOSP puntuale: https://android.googlesource.com/platform/system/sepolicy/+/0d8e2fe39e92f22006460b45c7705cf06e3c30b1/private/isolated_app.te

La regola sui file descriptor non equivale a un'autorizzazione a eseguire un ELF ricevuto: la policy elenca permessi di lettura/scrittura/mapping ma non concede `execute`. Non si deve assumere che `execve`/FD execution funzioni. Questa condizione richiederebbe una prova specifica su dispositivo, ma l'assenza del permesso nella policy di riferimento è già un blocker per l'attuale disegno.

### 3. Il provider broker corrente usa TCP loopback

`coordination/worker/provider_broker.py` usa `ThreadingHTTPServer`, fa bind su `127.0.0.1` e restituisce a Goose un URL HTTP loopback. Il client Goose deve quindi aprire una nuova connessione TCP.

Il processo isolated non può creare quella connessione. Passargli un socket TCP già aperto non basta: il binario Goose v1.60.2 non espone nell'adapter corrente un contratto per adottare un socket FD già connesso. Non è stato trovato nel repository un trasporto HTTP su FD/Binder o su socket Unix.

### 4. La workspace MCP corrente usa stdio e un processo figlio

`coordination/worker/goose_executor.py` configura l'estensione `tab_workspace` come server MCP STDIO e avvia il relativo processo Python. Lo script è parte dell'installazione Termoose sotto Termux. Il servizio isolated non può assumere accesso al path Termux, né deve ottenere una capability generica per eseguire processi.

Un servizio Binder dovrebbe sostituire il trasporto MCP STDIO con richieste IPC tipizzate, validate e limitate per ogni operazione di workspace.

## Conseguenza architetturale

Per riutilizzare Goose dentro un vero processo isolated servirebbero almeno:

1. una build Goose Android-native/in-process, non il binario Linux musl attuale avviato da path;
2. un connector HTTP capace di consumare un socket già aperto e passato via Binder, oppure un protocollo provider relay nativo su Binder/AF_UNIX;
3. un adapter workspace Binder al posto del server MCP STDIO avviato come subprocess;
4. un contratto per processi figli, timeout, output, cancellazione e cleanup che non dipenda da shell o da accesso generale alla HOME;
5. prove su dispositivo di UID/SELinux, file access, socket, processi, resource limits e resistenza a replay/IPC non autorizzato.

Questa non è una piccola modifica al launcher. È un porting/riscrittura dell'integrazione Goose e del provider/workspace transport, con costi e rischi non giustificati prima di una prova tecnica dedicata.

## Alternative compatibili con i vincoli attuali

| Percorso | Valutazione |
|---|---|
| Goose v1.60.2 attuale dentro isolatedProcess | **NO-GO**: accesso eseguibile e socket non compatibili con il contratto corrente |
| Goose nel Termux primario, same-UID, con sola MCP filesystem | Può limitare gli strumenti esposti, ma **non è isolamento OS**; non apre il gate di task reali |
| Agente Android nativo con Binder, senza Goose CLI | Tecnicamente distinto e potenzialmente fattibile, ma richiede una nuova implementazione; non è una scorciatoia |
| Work profile / secondo utente / runner remoto | Fuori dall'ambito e dai vincoli correnti; non adottati |

## Prossimo percorso raccomandato

Mantenere Termux come coordinatore e non costruire l'APK isolated per il binario attuale. Prima di investire in un porting nativo, chiudere la readiness Git-only e preparare una decisione separata su un agente Android Binder nativo, con scope limitato a:

- ricevere un task e una workspace capability one-shot;
- chiedere al coordinatore le completion provider tramite IPC, senza possedere credenziali o socket di rete;
- leggere/scrivere esclusivamente file autorizzati tramite Binder;
- non eseguire shell, subprocess o codice task nel processo isolato;
- restituire patch e report al coordinatore, che ripete i controlli e gestisce branch/PR draft.

Questa variante sarebbe un agente di modifica file, non un Goose CLI sandboxato e non eseguirebbe test arbitrari. Per eseguire test di progetto servirebbe un ulteriore confine OS verificato.

## Stato dei gate

- `GOOSE_INVOCATION_GATE_PASSED = True` resta limitato ai metadata probe e synthetic smoke fissi con grant one-shot.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso.
- Il provider-backed smoke del giorno 8 dicembre ha verificato una sola completion sintetica, non task execution.
- Nessun APK creato/installato; nessun test runtime o Binder sul dispositivo.
- Nessuna invocazione Goose aggiuntiva, task, claim, publish, merge, deploy o modifica Termux.
- La precedente autorizzazione one-shot resta consumata.

## Fonti

- AOSP SELinux `isolated_app.te`: https://android.googlesource.com/platform/system/sepolicy/+/0d8e2fe39e92f22006460b45c7705cf06e3c30b1/private/isolated_app.te
- Android Developers, manifest Service e `android:isolatedProcess`: https://developer.android.com/guide/topics/manifest/service-element

**Conclusione:** non proseguire con un APK wrapper che tenti di eseguire l'attuale Goose. La strada isolatedProcess resta possibile soltanto con un agente Android nativo e un nuovo protocollo IPC; il suo sviluppo va trattato come un progetto separato, non come una patch rapida al TAB executor.


## Disegno successivo possibile — agente nativo Binder (non approvato)

Se si vuole mantenere un confine OS locale senza riusare il binario Goose, il candidato coerente è un agente nativo nel companion APK. Non è un wrapper Goose e non è ancora una decisione di implementazione.

### Confini dei processi

- **Termux coordinator (trusted):** conserva Kai Router, credenziali, LocalPolicy, Git, workspace reale, controlli statici e publisher. Non passa credenziali o path HOME al modello.
- **Companion host (trusted bootstrap minimale):** espone un endpoint Android IPC esplicito, autentica il chiamante Termux e avvia/lega il servizio isolated. Non conserva chiavi provider o dati personali.
- **Isolated agent (untrusted):** contiene soltanto il loop agente e la logica di tool-call; non crea socket TCP/UDP, non apre file Termux, non avvia subprocess, non esegue shell e non riceve credenziali.
- **Binder capability bridge:** il coordinator risponde alle richieste di completion inoltrandole al Kai Router e serve le operazioni workspace attraverso l'oggetto `WorkspaceCapability` esistente. Il processo isolated riceve solo input/output JSON bounded e risultati delle singole operazioni.

### Contratto IPC minimo proposto

| Metodo | Direzione | Vincolo |
|---|---|---|
| `startTask(taskEnvelope, grant)` | Termux → host → isolated | grant one-shot, task ID e digest vincolati; rifiuto replay |
| `requestCompletion(messages, tools, limits)` | isolated → coordinator | solo schema provider allowlisted; credenziali trattenute dal coordinator |
| `workspaceList/Read/Write/Create/Delete(path, ...)` | isolated → coordinator | ogni operazione delegata a `WorkspaceCapability`; nessun path assoluto |
| `cancel(taskId)` | Termux → isolated | cancellazione cooperativa e terminazione forzata dal supervisore |
| `report(taskId, status, digests)` | isolated → Termux | output bounded; coordinator ricalcola digest e non si fida dei valori dichiarati |

Il processo isolated non dovrebbe avere un'interfaccia generica per aprire file descriptor, eseguire comandi o chiamare URL arbitrari. Le completion sono richieste applicative al coordinator, non socket consegnati al modello. Il ContentProvider sarebbe soltanto il ponte di bootstrap e di stream; ogni metodo deve avere allowlist, schema stretto, limiti byte, nonce one-shot e controllo caller UID.

### Limite funzionale della prima versione

Questa architettura può produrre modifiche ai file del workspace e report, ma **non esegue codice task**. Non può lanciare test, build o script. Il coordinator può eseguire soltanto controlli deterministici fidati che non eseguono il codice modificato; la pubblicazione resta separata e supervisionata. Un executor di test richiederebbe un ulteriore confine OS dimostrato.

### Questioni da risolvere prima di scrivere il companion

1. **Bootstrap Termux → APK:** candidato repository-level: il comando Android `/system/bin/content` supporta `call`, `read` e `write` verso un ContentProvider; il provider può quindi esporre un protocollo bounded e stream tramite `openFile`, senza socket di rete. Il sorgente AOSP mostra che `content call` inoltra il metodo e le extras al provider e che `content read/write` usa un `ParcelFileDescriptor`. Per caller non-shell `resolveCallingPackage()` restituisce null: il provider deve autenticare `Binder.getCallingUid()` e verificare il package/UID nel processo host, non fidarsi del parametro package. La documentazione API avverte che `ContentProvider.call()` non applica controlli granulari e che il provider deve implementare i propri controlli. Resta da verificare che Termux possa eseguire `/system/bin/content` sul dispositivo e che il caller UID osservato sia quello Termux. Fonti: https://android.googlesource.com/platform/frameworks/base/+/792926a/cmds/content/src/com/android/commands/content/Content.java e https://developer.android.com/reference/android/content/ContentProvider#call(java.lang.String,java.lang.String,java.lang.String,android.os.Bundle).
2. **Canale risultati:** definire come Termux invia task e workspace manifest e riceve report/patch senza condividere HOME o usare storage globale non protetto. Non assumere che `am` supporti trasferimento di file descriptor.
3. **Binder lifecycle:** gestire process death, timeout, transazioni grandi, chunking, cancellation, replay e cleanup.
4. **Provider relay:** fissare schema, limiti dimensione/turni, timeout, rate limit e diagnostica privacy-safe.
5. **Workspace bridge:** riusare le regole path/digest del worker senza esporre un file descriptor di directory troppo ampio.
6. **Device proof:** compilare/installare il companion soltanto dopo autorizzazione distinta; dimostrare UID/SELinux reali, impossibilità di aprire HOME, assenza di socket TCP/UDP, assenza di subprocess e cancellazione completa.

**Gate per la fase successiva:** prima una prova repository-only del bootstrap/IPC contract; poi, solo con autorizzazione separata, build/installazione e test sintetici sul dispositivo. Nessun task reale finché il threat model e i test avversariali non sono superati.
