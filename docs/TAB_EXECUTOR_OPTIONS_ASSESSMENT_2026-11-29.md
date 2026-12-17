# TAB — valutazione delle alternative per l'executor automatico

**Data:** 29 novembre 2026  
**Stato:** valutazione tecnica preliminare; nessuna piattaforma approvata, nessuna modifica a D-022 e nessuna autorizzazione al deployment.  
**Obiettivo:** individuare il percorso più breve che porti ad automazione reale senza esporre il Termux personale, i servizi Termoose o i dati dell'utente a task remoti non confinati.

## 1. Conclusione esecutiva

Non esiste, nelle evidenze attuali, un modo sicuro per far eseguire automaticamente task remoti a Goose nel Termux personale: il processo opera con l'UID dell'app e le prove unshare del 29 novembre non hanno consentito di creare i namespace richiesti. PRoot, una directory dedicata o le approval policy di Goose non sostituiscono un confine OS.

Le due strade concrete da valutare sono:

1. **Termux separato in un profilo Android di lavoro**: candidato prioritario per mantenere l'esecuzione sul dispositivo e non spostare i servizi Termoose. L'isolamento tra profili/app è una capacità nativa di Android; rete, accesso a loopback, compatibilità Termux/Goose e impossibilità di raggiungere il profilo personale devono però essere provati sul dispositivo.
2. **Runner GitHub-hosted effimero**: candidato più rapido per prototipi di coding repository-only. GitHub documenta che i runner hosted usano VM effimere e pulite; ciò non equivale a egress allowlist, non rende sicura la disponibilità di segreti al codice non attendibile e non consente l'accesso ai servizi locali del telefono. È quindi un percorso alternativo, non la sostituzione automatica di Goose su Termux.

Nel frattempo TAB Git-only deve proseguire: il prossimo traguardo utile è un publisher supervisionato che consumi policy e report, crei esclusivamente branch/PR draft e ripeta le verifiche immediatamente prima della mutazione. Questo consente di automatizzare il trasporto e i controlli, ma non l'esecuzione di codice generato da un agente.

## 2. Requisiti non negoziabili

Un executor accettabile deve dimostrare, fuori dal modello:

- filesystem separato dal Termux personale, dai profili Goose e dai dati Android;
- processi figli limitati e terminabili con timeout hard;
- rete deny-by-default e allowlist verificabile, senza accesso implicito a loopback, LAN o servizi Termoose;
- risorse e output bounded;
- nessuna credenziale personale visibile al modello o ai comandi del task;
- workspace ricostruita da commit SHA verificato, con scope locale immutabile e controlli ripetuti prima della pubblicazione;
- test avversariali su path traversal, symlink, processi persistenti, lettura di file esterni, egress e accesso ai servizi locali.

Il prompt, il branch Git, il cwd, la modalità approve, il profilo Goose separato e PRoot non soddisfano da soli questi requisiti.

## 3. Candidato A — secondo Termux in un profilo Android di lavoro

### Perché merita il primo test

Android assegna UID distinti alle applicazioni e applica un application sandbox a livello kernel. I work profile sono profili separati che isolano app e dati di lavoro dal profilo personale. Android supporta inoltre VPN per-app e VPN always-on; in modalità lockdown il sistema può bloccare il traffico che non attraversa la VPN. Un DPC in modalità profile owner può imporre una VPN always-on al profilo di lavoro.

Fonti ufficiali:
- Android Application Sandbox: https://source.android.com/docs/security/features
- Android Work Profiles: https://developer.android.com/work/managed-profiles
- VPN, always-on e per-app: https://developer.android.com/develop/connectivity/vpn
- Android Enterprise networking / profile owner: https://developer.android.com/work/dpc/network-telephony.html

### Architettura candidata

- Profilo personale: Termux attuale, router, modelli locali, Agenda, Mindwtr, rish/Shevery e dati personali restano dove sono.
- Profilo di lavoro: seconda installazione Termux, checkout TAB dedicato, profilo Goose dedicato e nessuna copia delle credenziali/configurazioni personali.
- Scambio dati: solo bundle di workspace e risultati esplicitamente trasferiti attraverso un broker/adapter ristretto; mai condivisione diretta di HOME o storage.
- Rete: valutare VPN del profilo con lockdown e policy egress. Il solo fatto di avere un work profile non dimostra che la rete sia limitata agli endpoint desiderati.
- Pubblicazione: credenziali effimere o brokerizzate, mai disponibili alla shell del task.

### Limiti da verificare

1. Che il dispositivo consenta la creazione e la gestione del work profile senza alterare il profilo personale.
2. Che Termux e la build Goose prevista siano installabili e funzionino nel profilo separato.
3. Che il processo nel profilo di lavoro non possa leggere file, config, processi o servizi del profilo personale.
4. Che loopback e servizi in ascolto nel profilo personale non siano raggiungibili dal profilo di lavoro. La separazione dei dati tra profili non prova da sola la separazione della rete locale.
5. Che la VPN possa essere resa fail-closed e che la policy possa limitare gli endpoint. La documentazione Android descrive il framework VPN, ma non certifica la configurazione concreta del dispositivo né il provider VPN scelto.
6. Che rish/Shevery non conceda un canale laterale verso il profilo personale. Per la prima versione dell'executor il device bridge deve restare disabilitato.
7. Che processi figli, timeout e cleanup siano controllabili nel contesto Termux del profilo.

### Valutazione

**[CANDIDATO PRIORITARIO DA PROVARE]** È quello più coerente con l'obiettivo di mantenere Goose e i servizi Termoose sul telefono, ma non è ancora una sandbox dimostrata. Se non si può dimostrare isolamento di filesystem, loopback e rete, il candidato va respinto per task remoti.

## 4. Candidato B — runner GitHub-hosted effimero

GitHub documenta che i runner hosted vengono eseguiti in VM effimere e pulite. La stessa documentazione avverte che i self-hosted runner non hanno la medesima garanzia di ambiente effimero e possono essere compromessi in modo persistente da codice non attendibile.

Fonti:
- GitHub Actions secure use: https://docs.github.com/en/actions/reference/security/secure-use
- GitHub Actions runner images: https://github.com/actions/runner-images

### Uso limitato che può avere senso

- Un job effimero per task repository-only, senza segreti personali e con permessi GitHub minimi.
- Il job che esegue codice non attendibile non riceve credenziali di scrittura né token provider.
- Un job separato su runner nuovo riceve solo un artifact trattato come input non attendibile, lo valida e pubblica branch/PR draft con permessi strettamente limitati.
- Nessun self-hosted runner su Termux o su una VM persistente per eseguire task remoti non attendibili.
- Nessun accesso diretto ad Agenda, Mindwtr, rish, modelli locali o servizi del telefono.

### Limiti

- La VM effimera riduce la persistenza tra task, ma non equivale a rete deny-by-default: il controllo egress deve essere progettato e verificato separatamente.
- Non si devono esporre token, chiavi provider o segreti al processo che esegue codice non attendibile. Separare i job riduce il rischio ma richiede una verifica rigorosa degli artifact e del confine tra job.
- L'executor remoto cambia il luogo di esecuzione e non sostituisce l'agente operativo locale previsto da D-022.
- Costi, limiti di minuti, latenza e compatibilità di Goose/estensioni devono essere misurati prima di adottarlo.

### Valutazione

**[FALLBACK PER CODING REPOSITORY-ONLY]** È probabilmente il prototipo più rapido per verificare un executor effimero, ma non automatizza le operazioni locali sul telefono e richiede una decisione separata se si vuole farvi girare Goose.

## 5. Opzioni da non promuovere

| Opzione | Motivo |
|---|---|
| Goose automatico nel Termux personale | Nessun confine OS verificato; accesso potenziale a file e processi raggiungibili dall'UID Termux |
| Termux + PRoot come sandbox | Non confina in modo affidabile un processo ostile rispetto allo stesso UID |
| Solo directory dedicata / HOME separata | Riduce contaminazione accidentale, non limita i permessi OS |
| Goose approval mode / prompt / allowlist MCP da soli | Riduzione della superficie di tool, non isolamento di filesystem, processi e rete |
| Self-hosted runner persistente | Un task ostile può compromettere l'ambiente e lasciare persistenza |
| Executor remoto con segreti nel processo agente | Il modello o la shell potrebbero leggere/esfiltrare le credenziali |

Goose documenta che il Developer Extension, che fornisce shell e strumenti di sviluppo, e l'Extension Manager sono abilitati per default nella configurazione standard. Le permission policy e la selezione degli strumenti restano difese in profondità, non un confine OS:
https://goose-docs.ai/docs/getting-started/using-extensions/

## 6. Percorso raccomandato per arrivare prima all'automazione

### Traccia 1 — TAB Git-only (continuare subito)

1. Completare la review cumulativa delle PR stacked #43–#67 e mantenere tutte le PR draft.
2. Chiudere i finding concreti su workspace, Git config/remote, report, scope e stato persistente.
3. Implementare un publisher one-shot supervisionato: genera un singolo commit snapshot dal workspace verificato, ricontrolla digest/base/scope/report/secret scan immediatamente prima del push e crea solo una PR draft.
4. Testare l'intero ciclo con bare remote e provider PR fittizio; nessun push a main, nessun merge, nessuna esecuzione del codice task.
5. Solo dopo la review, usare TAB per trasportare task e risultati con controlli deterministici.

### Traccia 2 — executor locale isolato (solo progettazione e prove non mutative)

1. Verificare la fattibilità del work profile sul modello OnePlus/Android effettivo.
2. Definire un test avversariale sintetico che provi filesystem, loopback, rete, processi figli e accesso tra profili.
3. Non installare né avviare Goose nel profilo separato finché non è disponibile un piano approvato e reversibile.
4. Se il work profile non supera i test, passare alla valutazione del runner effimero remoto, senza cambiare D-022 per inferenza.

### Traccia 3 — integrazione Goose (bloccata)

Solo dopo che un executor supera i test OS e un piano backup/rollback è stato approvato: chiarire provenienza/versione della CLI, predisporre un profilo TAB senza segreti personali, aggiungere adapter one-shot, timeout e process-tree cleanup, quindi testare fixture sintetiche. Il primo task reale richiederà autorizzazione separata.

## 7. Decisione e stato

- **Decisione proposta:** valutare per primo il work profile Android come candidato locale; mantenere il runner GitHub-hosted come fallback per coding repository-only.
- **Non deciso:** creazione del work profile, installazioni, uso di VPN, executor remoto, modifica di D-022, Goose automatico o deployment.
- **Non autorizzato:** esecuzione di task remoti nel Termux personale, self-hosted runner persistente, accesso ai dati personali/device, merge o push a main.
- **Prossimo gate:** completare il publisher Git-only e preparare una checklist di fattibilità del work profile che non richieda ancora modifiche al telefono.

Questa valutazione è una proposta basata su documentazione pubblica e sul preflight Termux già registrato. Non è una verifica del comportamento effettivo del OnePlus Nord 4, del work profile, della VPN o di Goose in un profilo separato.


## Addendum — rivalutazione: utente Android secondario prima del Work Profile (29 novembre 2026)

La documentazione Android consultata dopo la prima stesura indica un candidato locale più semplice e potenzialmente più adatto: **un utente Android secondario dedicato a TAB/Goose**, invece di un managed Work Profile.

### Evidenze

- AOSP descrive ogni utente Android come ambiente con dati delle app distinti; gli utenti secondari possono essere rimossi e possono restare in background mentre un altro utente è attivo, mantenendo la connettività di rete quando il sistema li lascia in esecuzione: https://source.android.com/docs/devices/admin/multi-user
- Android 16 CDD impone, sui dispositivi che implementano multi-user, directory di storage condiviso separate e isolate per ciascun utente e vieta alle app di un utente di leggere/scrivere i file di un altro utente: https://source.android.com/docs/compatibility/16/android-16-cdd
- Android consente una VPN distinta per ciascun utente o work profile. Always-on VPN con blocco delle connessioni non-VPN può fornire un comportamento fail-closed, se configurato e verificato: https://developer.android.com/develop/connectivity/vpn
- Il manuale Nord 4 disponibile pubblicamente documenta il percorso Settings → Users & accounts → Multiple users e la creazione di utenti aggiuntivi. È una copia non ospitata sul dominio OnePlus e precede Android 16: va verificato che il menu sia ancora presente nel firmware effettivo del dispositivo: https://www.devicemanuals.eu/wp-content/uploads/2024/11/oneplus-nord4.pdf

### Architettura locale candidata aggiornata

- Utente principale: resta invariato; Termux attuale, router, modelli, Agenda, Mindwtr, rish/Shevery e dati personali non vengono spostati.
- Utente secondario dedicato: seconda installazione Termux con checkout TAB e Goose separati, senza copiare HOME, configurazioni, cronologia o credenziali personali.
- Rete dell'utente secondario: VPN per-utente con always-on e lockdown; policy di egress limitata agli endpoint indispensabili. Il lockdown impedisce traffico non-VPN, ma la allowlist delle destinazioni deve essere implementata dal provider VPN e verificata.
- Comunicazione tra utenti: nessuna condivisione diretta di filesystem. In una fase successiva, solo bundle o API brokerizzate e allowlist.
- Device bridge: rish, Shevery e ADB restano disabilitati nell'utente secondario. Non si concede al worker un'identità shell privilegiata. Le automazioni sul dispositivo richiedono un adapter separato, ristretto e autorizzato.

### Perché è preferibile al Work Profile come primo candidato

Un utente secondario è un utente Android autonomo, non un profilo gestito legato all'utente principale; non richiede Shelter o un DPC di terze parti per creare il confine tra i dati dei due utenti. La documentazione AOSP esplicita la separazione dei dati e la possibilità di esecuzione in background. Per un profilo di lavoro, invece, le policy gestite e l'imposizione della VPN always-on dipendono dal DPC/profile owner.

### Limiti che restano da provare sul OnePlus Nord 4

1. Il menu Multiple users deve essere effettivamente disponibile nell'attuale OxygenOS 16; la documentazione del modello non prova lo stato del firmware installato.
2. Termux deve poter essere installato/abilitato nell'utente secondario e mantenere i processi necessari senza che Android li sospenda in modo incompatibile con il worker.
3. Il test deve provare che l'utente secondario non possa leggere file privati, storage condiviso, config, processi o socket Unix dell'utente principale.
4. **Loopback e servizi locali:** la separazione dei file tra utenti non dimostra che un processo secondario non possa raggiungere servizi TCP in ascolto su 127.0.0.1 o sulla LAN. Questo test è obbligatorio.
5. La VPN deve essere per-utente, always-on e lockdown; l'egress deve essere allowlist e il test deve verificare che una VPN non disponibile blocchi il traffico.
6. La connettività in background descritta da AOSP non garantisce che Android non termini processi per memoria, Doze o politiche OEM; servono test di durata e ripresa.
7. rish/Shevery/ADB devono restare assenti o disabilitati nell'utente secondario; non presumere che un bridge autorizzato nell'utente principale sia confinato automaticamente.

### Stato aggiornato della raccomandazione

**[CANDIDATO PRIORITARIO DA PROVARE]** Utente Android secondario dedicato a TAB/Goose.  
**[ALTERNATIVA]** Work Profile gestito, se l'utente secondario non è disponibile o non supera i test.  
**[FALLBACK]** Runner GitHub-hosted effimero per coding repository-only.

La raccomandazione resta solo progettuale. Non creare l'utente, installare Termux/Goose, configurare VPN o modificare D-022 senza piano reversibile e autorizzazione esplicita. Il primo test sul dispositivo dovrà limitarsi a verificare la disponibilità del menu e la possibilità di creare/rimuovere un utente vuoto; i test di isolamento richiedono poi un protocollo separato.


## Addendum — Device Owner Shevery e menu utenti assente (29 novembre 2026)

L'utente ha confermato che **Shevery è configurato come Device Owner** sul OnePlus Nord 4. Ha inoltre riferito che in Settings → Users & accounts → Multiple users compare «Add account», ma non «Add user», anche dopo aver abilitato «Multiple users».

Questi due elementi rendono plausibile che una policy del Device Owner stia impedendo l'aggiunta di utenti o profili gestiti, ma **non dimostrano ancora quale restrizione sia attiva**. Non attribuire automaticamente il menu assente a Shevery: possono intervenire anche personalizzazioni OxygenOS o limiti del firmware.

### Conseguenze per la valutazione

- Non è possibile registrare OwnDroid come un secondo Device Owner: Android ammette un solo Device Owner.
- Non presumere che OwnDroid possa creare un Work Profile mentre Shevery mantiene il Device Owner; una policy di sistema o del DPC può impedirlo.
- Non disattivare, rimuovere o trasferire Shevery come tentativo esplorativo. Il Device Owner esistente fa parte dell'infrastruttura Android già usata e va preservato.
- La creazione di un utente Android secondario resta non verificata e non va più trattata come percorso prioritario operativo finché non si identifica la policy che nasconde/blocca «Add user».
- MDPC, essendo un fork di OwnDroid, non costituisce un workaround dimostrato per il vincolo del Device Owner.

### Diagnostica non mutativa richiesta

Prima di installare DPC aggiuntivi o modificare policy, acquisire in sola lettura lo stato delle restrizioni utente e del Device Policy Manager, cercando almeno `no_add_user` e `no_add_managed_profile`. La diagnosi deve distinguere:
1. restrizione effettivamente impostata dal Device Owner;
2. restrizione imposta dal sistema/OEM;
3. funzione multi-user disabilitata o non esposta da OxygenOS.

Fino a questa verifica, non usare comandi `pm set-user-restriction`, root, rimozione del Device Owner o procedure di ownership transfer.

**Stato:** [DICHIARATO - UTENTE, 29-11-2026] Shevery è Device Owner; «Add user» non è visibile. [DA VERIFICARE] origine e nome della restrizione. Nessuna modifica al telefono.


### Esito diagnostica read-only (29 novembre 2026)

L'output fornito dall'utente di `adb shell dumpsys user` mostra, per l'utente interrogato:

- `no_add_user` tra le restrizioni effettive;
- `no_add_managed_profile` tra le restrizioni effettive;
- anche `no_add_private_profile` e `no_add_clone_profile` tra le restrizioni effettive;
- la sezione **Device policy restrictions** riporta `none`;
- `Can have profile: true`.

Quindi l'assenza di «Add user» è coerente con `no_add_user` effettivamente applicata; anche la creazione di un managed Work Profile è ostacolata da `no_add_managed_profile`. Tuttavia, poiché la sezione Device policy restrictions è `none`, questo output **non attribuisce tali restrizioni a Shevery/Device Owner**: non è corretto concludere che Shevery le abbia impostate. L'origine può essere una restrizione di sistema/OEM o un'altra sorgente non identificata da questo estratto. `Can have profile: true` non annulla le restrizioni esplicite elencate.

L'utente ha inoltre confermato che **Shevery è aggiornato all'ultima versione disponibile** al 29 novembre 2026. La versione numerica non è stata fornita e non viene quindi inventata.

### Impatto operativo

- Utente secondario e Work Profile non sono attualmente percorsi praticabili tramite i normali menu/API finché le restrizioni effettive restano attive.
- Non tentare di aggirarle con root, `pm set-user-restriction`, rimozione/trasferimento del Device Owner o installazione di un secondo DPC.
- La causa precisa resta non attribuita; il dato `Device policy restrictions: none` riduce il supporto all'ipotesi che le restrizioni provengano dalle policy DPM di Shevery, ma non identifica da solo il componente che le ha impostate.
- Shevery resta installato, aggiornato e invariato. Nessuna modifica al dispositivo è stata effettuata.


### Addendum — modalità Dhizuku di OwnDroid tramite stub Shevery (29 novembre 2026)

L'utente chiarisce che **OwnDroid è operativo in modalità Dhizuku tramite lo stub di Shevery**. Questo identifica il canale usato da OwnDroid, ma non dimostra che l'app disponga dei privilegi necessari a creare un utente secondario né che possa rimuovere le restrizioni di sistema.

La documentazione di OwnDroid elenca la gestione/creazione degli utenti tra le funzioni dell'app, ma specifica che le restrizioni impostate dal sistema non sono modificabili dal Device Owner; l'eventuale creazione deve essere tentata dall'interfaccia OwnDroid solo quando esiste una base tecnica per ritenerla consentita. Il manutentore ha inoltre documentato, in un caso Android 16, crash intermittenti attribuiti a Dhizuku durante operazioni sulle restrizioni; ha ribadito che OwnDroid non può disattivare restrizioni utente impostate dal sistema:
- OwnDroid README, sezione Users e Create work profile / user: https://github.com/BinTianqi/OwnDroid/blob/master/Readme.md
- OwnDroid issue #226, discussione del manutentore su restrizioni di sistema e crash Dhizuku: https://github.com/BinTianqi/OwnDroid/issues/226
- Documentazione Shevery sul Device Owner e App Delegation: https://github.com/HmnDev-Tech/shevery/blob/main/docs/device-owner.md

**Decisione operativa:** non creare ancora l'utente e non provare a cancellare/toggle le restrizioni. Prima occorre verificare in sola lettura quali capacità esponga lo specifico stub Shevery a OwnDroid e se la schermata Users di OwnDroid riconosca la restrizione come imposta dal sistema. Il fatto che OwnDroid sia «operativo» via Dhizuku non equivale a una verifica della capacità di creare utenti. Nessun comando mutativo, root, modifica policy o intervento su Shevery è autorizzato da questa valutazione.

**Stato:** [DICHIARATO - UTENTE, 29-11-2026] OwnDroid operativo tramite Dhizuku usando lo stub di Shevery. [DA VERIFICARE] privilegi effettivamente esposti dallo stub per la gestione utenti e compatibilità con le restrizioni effettive già rilevate.

### Chiarimento UI OwnDroid — comando Create user visibile (29 novembre 2026)

L'utente precisa che nella schermata Users di OwnDroid il comando **Create user è effettivamente disponibile**; la proposta di usare OwnDroid era già basata su questa disponibilità. La precedente richiesta di verificare nuovamente la presenza del comando era quindi ridondante.

La presenza del comando nell'interfaccia conferma che OwnDroid espone l'azione, ma non prova che l'operazione venga accettata dal servizio Dhizuku/stub Shevery o dal sistema Android, né che possa superare `no_add_user`. Non è stato premuto il comando e non è stata avviata alcuna creazione.

**Stato aggiornato:** interfaccia OwnDroid mostra Create user; esito dell'operazione non verificato. La creazione resta una possibile prova da valutare, ma prima occorre decidere se il tentativo sia reversibile e quali effetti collaterali possa avere sul dispositivo. Nessun workaround root o modifica delle restrizioni.

### Esito creazione utente tramite OwnDroid (29 novembre 2026)

L'utente riferisce che ha avviato **Create user** dalla schermata Users di OwnDroid (modalità Dhizuku tramite stub Shevery) e che OwnDroid ha segnalato il completamento e mostrato il serial number **1003**; il vero Android user ID è **10**. Questo aggiorna l'evidenza precedente: il percorso OwnDroid non è soltanto un comando visibile nell'interfaccia, ma ha restituito un ID a seguito dell'operazione.

L'esito è un forte indizio che la creazione sia stata accettata; non è ancora una verifica indipendente dello stato Android né della natura/attivazione dell'utente. Non concludere ancora che il profilo sia pronto per TAB/Goose, che sia un utente secondario completo o che le restrizioni no_add_user siano state rimosse: la loro origine e il loro stato dopo l'operazione non sono stati nuovamente diagnosticati.

**Prossimo controllo, in sola lettura:** verificare che Android elenchi l'utente 1003 (ad esempio con adb shell pm list users) e acquisirne lo stato con adb shell dumpsys user. Non avviare/switchare l'utente, non installare app, non modificare policy e non intervenire su Shevery finché la registrazione e il tipo di utente non sono confermati. I test di isolamento richiesti per l'executor restano comunque obbligatori.

**Stato aggiornato:** [DICHIARATO - UTENTE, 29-11-2026] OwnDroid ha segnalato la creazione; il serial number mostrato era 1003, mentre l'Android user ID effettivo è 10. [DA VERIFICARE - READ-ONLY] presenza e stato dell'utente 1003 nella lista utenti Android. Nessuna ulteriore modifica al dispositivo è stata richiesta.


### Verifica Android successiva — discrepanza ID OwnDroid (29 novembre 2026)

L'utente ha fornito l'output di `adb shell pm list users`:

- `UserInfo{0:Francesco:4c13} running`
- `UserInfo{10:termoose:400}`

L'elenco mostra l'utente principale 0 e un utente denominato `termoose` con ID Android 10; **non mostra un utente con ID 1003**. Questo non conferma quindi che `1003`, restituito da OwnDroid, sia l'ID Android dell'utente appena creato. Resta possibile che OwnDroid mostri un identificativo differente (ad esempio un seriale) oppure che la creazione non abbia generato un nuovo utente visibile nell'elenco; non scegliere tra queste ipotesi senza ulteriori dati.

**Prossimo controllo read-only:** confrontare l'output completo di `adb shell dumpsys user` per gli utenti 10 e 1003, se presente, e i relativi campi ID/serial. Non avviare o cambiare utente e non installare app finché l'identità dell'utente creato non è chiarita.


### Correzione identificativo utente (29 novembre 2026)

L'utente corregge l'identificativo comunicato nel messaggio precedente: **1003 è il serial number, non l'Android user ID**. L'output di `adb shell pm list users` mostra:

- `UserInfo{0:Francesco:4c13} running`
- `UserInfo{10:termoose:400}`

Pertanto l'utente Android secondario è **ID 10**, con nome `termoose`; l'utente principale è ID 0 (`Francesco`) ed è indicato come `running`. La lista non indica `running` per l'utente 10, quindi non va desunto che sia attivo o avviato. La presenza di `UserInfo{10:termoose:400}` conferma che Android registra l'utente secondario. Il serial number 1003 va trattato separatamente dall'user ID.

**Stato:** [VERIFICATO - OUTPUT ADB FORNITO, 29-11-2026] Android elenca l'utente `termoose`, ID 10. Nessuna prova ancora di avvio, installazione app o isolamento effettivo per TAB/Goose.


### Avvio dell'utente secondario (29 novembre 2026)

L'utente conferma che l'utente Android **termoose (ID 10) si avvia correttamente**. L'ambiente è al momento vuoto: non sono ancora state installate app né configurati Termux, Goose o TAB.

Questo aggiorna la precedente nota secondo cui l'avvio non era ancora verificato. È confermata la possibilità di avviare l'utente secondario, ma non è ancora dimostrato che costituisca un sandbox adeguato per l'executor: restano da verificare separazione filesystem/processi, accesso a loopback e LAN, VPN/egress fail-closed, comportamento in background e assenza di canali laterali verso Shevery/rish/ADB.

**Stato:** [VERIFICATO - CONFERMA UTENTE, 29-11-2026] l'utente 10 si avvia; ambiente vuoto. [NON ESEGUITO] installazione/configurazione di Termux, Goose o TAB e test di isolamento. Nessuna modifica alle policy o a Shevery.


---



## Decisione D-025 — early alpha su Termux principale (7 dicembre 2026)

Il target operativo è il Termux principale, con rischio same-UID accettato consapevolmente ma senza dichiarare sandbox o isolamento OS. Non si perseguono VM, PRoot, Nix-on-Droid, FluxLinux, profili Android alternativi o runner remoti. D-024 resta sospesa per il blocco del bootstrap Termux nel profilo secondario.

Questa decisione non apre `GOOSE_INVOCATION_GATE_PASSED` né `GOOSE_EXECUTION_GATE_PASSED`: entrambi restano False. L'autorizzazione del 3 dicembre era limitata al task sintetico `TAB-20261203-001`; il preflight si fermò prima dell'avvio Goose e il task rimase claimed senza receipt di esecuzione. Prima di ogni nuovo tentativo è necessaria l'ispezione read-only del claim e una nuova autorizzazione one-shot. Nessun task reale, polling esecutivo o pubblicazione è autorizzato da quella prova.
