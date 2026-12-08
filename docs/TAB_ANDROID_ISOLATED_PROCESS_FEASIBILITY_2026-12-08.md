# TAB — fattibilità di un executor Android isolatedProcess

**Data:** 8 dicembre 2026  
**Stato:** studio preliminare, non decisione architetturale e non autorizzazione a installare app o modificare Termux.  
**Obiettivo:** verificare se TAB può mantenere Termux come orchestratore primario e ottenere un confine OS Android per Goose, senza PRoot, VM, profili Android alternativi o runner remoti.

## Sintesi

Android espone un meccanismo OS nativo potenzialmente pertinente: un componente `Service` dichiarato con `android:isolatedProcess="true"` viene eseguito in un processo isolato, con UID distinto e senza permessi propri. La comunicazione avviene attraverso l'API Service/Binder. Non è un profilo Android alternativo e non richiede una VM.

La documentazione ufficiale AOSP descrive inoltre un modello capability-oriented: il processo isolato non può aprire direttamente i file privati dell'app o creare nuove connessioni TCP/UDP; può ricevere file descriptor già aperti tramite IPC. Le regole SELinux AOSP Android 14 consentono l'uso di socket TCP/UDP ricevuti via IPC, ma vietano la creazione di nuovi socket.

Questo rende `isolatedProcess` un candidato da valutare, non una soluzione già dimostrata. Il punto critico è che Goose usa un client HTTP che normalmente crea le proprie connessioni: non è stato dimostrato che possa usare un socket già aperto e passato via Binder. Anche l'avvio del binario Goose Termux dentro il processo isolato non è stato dimostrato.

## Evidenze documentali

1. Android Developers documenta `android:isolatedProcess`: se impostato a true, il servizio viene eseguito in un processo speciale isolato dal resto del sistema, senza permessi propri; la comunicazione avviene tramite Service API.  
   Fonte: https://developer.android.com/guide/topics/manifest/service-element

2. Il sorgente SELinux AOSP definisce il dominio `isolated_app` per i servizi con `isolatedProcess=true` e identifica gli UID isolati nell'intervallo Android dedicato. Le regole consentono accesso ai file dell'app già aperti e ricevuti via Binder/local IPC; non autorizzano l'apertura diretta dei file privati.  
   Fonte: https://android.googlesource.com/platform/system/sepolicy/+/0d8e2fe39e92f22006460b45c7705cf06e3c30b1/private/isolated_app.te

3. Le stesse regole AOSP Android 14 consentono al processo isolato di usare socket TCP/UDP ricevuti via IPC, ma dichiarano esplicitamente che la creazione di nuovi socket non è permessa. Le regole negano anche l'accesso diretto allo storage condiviso, salvo file descriptor passati al processo.  
   Fonte: https://android.googlesource.com/platform/system/sepolicy/+/0d8e2fe39e92f22006460b45c7705cf06e3c30b1/private/isolated_app.te

Queste fonti descrivono il modello Android/AOSP. Non provano che il firmware Pixel/Android 14 del dispositivo applichi ogni regola nello stesso modo né che il binario Goose possa essere eseguito in tale dominio.

## Architettura candidata

- **Termux resta il coordinatore:** intake Git, LocalPolicy, claim, workspace, report, broker provider e decisione di pubblicazione restano nel processo Termux principale.
- **Executor Android isolato:** un servizio locale in un piccolo APK companion, dichiarato con `android:isolatedProcess=true`, riceve un incarico one-shot tramite Binder. Non è un nuovo profilo utente Android; è un processo isolato con UID temporaneo.
- **Workspace come capability:** l'executor non riceve il path della home Termux né credenziali. Il workspace MCP trusted resta nel coordinatore e offre soltanto gli strumenti/path autorizzati. Se servono file descriptor, vengono passati esplicitamente e limitati.
- **Provider come capability:** il coordinatore apre la connessione al broker/router e può passare un socket FD già connesso. L'executor non deve poter creare connessioni arbitrarie.
- **Pubblicazione separata:** il processo isolato non riceve credenziali GitHub né può pubblicare; TAB ripete i controlli e pubblica il solo snapshot approvato.

## Blocchi tecnici da provare prima di considerarla fattibile

1. **Avvio del binario:** verificare se il Goose v1.60.2 staged (ELF aarch64 musl) può essere avviato da un servizio isolatedProcess senza accesso diretto alla home Termux. Non assumere che il percorso `$PREFIX/bin` o il file in staging sia leggibile/eseguibile dal nuovo UID.
2. **Provider HTTP:** verificare se il client Goose può usare un socket TCP già connesso passato via Binder. Se richiede `socket()/connect()` propri, il modello isolatedProcess AOSP li nega; servirà un trasporto IPC nativo supportato da Goose oppure il candidato va scartato.
3. **Workspace:** verificare che Goose non possa aprire file Termux per path e che l'unica superficie di lettura/scrittura sia il workspace MCP mediato dal coordinatore. Un semplice FD per l'intera directory non è sufficiente se consente path traversal.
4. **IPC e identità:** un companion APK deve esporre un'interfaccia minima al chiamante Termux. Il servizio deve autenticare il chiamante, legare ogni richiesta a un grant one-shot e rifiutare richieste duplicate, replay o provenienti da altri UID.
5. **Processi figli:** dimostrare che Goose e tutti i discendenti restino nel dominio/UID isolato, che i limiti di durata e output siano imposti fuori dal modello e che la terminazione sia completa.
6. **Prove avversariali:** tentare lettura di HOME/config/segreti, accesso a storage condiviso, creazione socket, accesso LAN/loopback non brokerizzato, processi persistenti e accesso ai servizi Android. Ogni tentativo deve fallire e produrre diagnostica priva di segreti.

## Criterio di decisione

Il candidato è accettabile soltanto se le prove sul dispositivo dimostrano UID/SELinux distinti, impossibilità di leggere direttamente i dati Termux, rete limitata a capability passate, workspace mediata e cleanup completo. Una dimostrazione documentale o un test su emulatore non sostituisce le prove sul dispositivo target.

Se l'avvio del binario o il trasporto HTTP richiedono di concedere al processo accesso generale a filesystem o rete, il candidato non soddisfa il threat model e va scartato.

## Stato e autorizzazioni

- Nessun APK companion è stato creato, installato o avviato.
- Nessun file Termux, socket, processo, configurazione o credenziale è stato letto o modificato.
- Nessun test runtime o prova di isolamento è stata eseguita.
- Nessun task TAB è stato eseguito.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.
- La precedente accettazione del rischio same-UID vale soltanto per il synthetic smoke controllato; non autorizza questo prototipo né task reali.

**Prossimo passo subordinato a decisione esplicita:** autorizzare soltanto una spike repository-only per verificare il contratto Binder/FD e la possibilità di eseguire il binario in isolatedProcess. L'eventuale build/installazione e ogni test sul dispositivo richiederebbero autorizzazioni separate.
