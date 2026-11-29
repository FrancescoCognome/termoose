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
