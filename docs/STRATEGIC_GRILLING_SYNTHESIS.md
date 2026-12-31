# Sintesi strategica del grilling — 31 dicembre 2026

**Stato:** documento canonico di requisiti e direzione strategica  
**Origine:** confronto strutturato con il proprietario del progetto, 30–31 dicembre 2026  
**Ambito:** visione, principi, requisiti trasversali e decisioni emerse; non è una specifica implementativa né una dichiarazione dello stato runtime.

Questo documento distilla le risposte del grilling in requisiti consultabili dall'intero progetto. Non sostituisce le specifiche dei singoli componenti, i contratti, le policy di sicurezza o la roadmap operativa. In caso di conflitto, le regole di sicurezza e autorizzazione canoniche prevalgono; per lo stato implementativo prevalgono codice, test, CI e verifiche live.

## 1. Come leggere questa sintesi

Le formulazioni distinguono:
- **Decisione concordata:** direzione esplicitamente scelta dal proprietario.
- **Requisito:** comportamento atteso, non necessariamente implementato.
- **Proposta/possibilità:** soluzione candidata che richiede analisi o decisione ulteriore.
- **Aperto:** scelta deliberatamente non risolta dal grilling.

Il consenso su un requisito non autorizza automaticamente modifiche al codice, al dispositivo, alle credenziali, alla governance o all'autonomia operativa. L'implementazione resta soggetta a specifiche, valutazione del rischio, autorizzazioni e test.

## 2. Scopo e priorità del prodotto

Segretar IA è un ecosistema agentico personale, inizialmente destinato ad Android/Termux e progettato attorno alle risorse reali del dispositivo. Deve integrare modelli locali e cloud, agenti, strumenti deterministici, servizi specializzati, memoria e conoscenza.

Le tre aree funzionali restano:
1. **Organizzazione personale:** agenda, calendario, attività e ottimizzazione del tempo.
2. **Esecuzione agentica:** sviluppo, operazioni e automazioni tramite capability autorizzate.
3. **Conoscenza:** acquisizione, organizzazione, recupero, verifica e progressiva evoluzione della conoscenza.

La priorità concreta immediata è rendere Segretar IA effettivamente utilizzabile sul OnePlus Nord 4. Il lavoro sul prodotto non deve trasformarsi in uno sviluppo indefinito fine a sé stesso: ogni investimento va valutato rispetto all'utilità reale che produce.

L'avvio funzionale deve privilegiare Second Brain, Knowledge Base e organizzazione, usando ICM, agenti, sub-agenti, recipes/sub-recipes, skill e router dove disponibili e verificati. Questi riferimenti descrivono una direzione architetturale: non attestano che tutti i componenti siano già integrati.

L'ecosistema deve poter cambiare modello senza perdere il contesto del lavoro. Modelli locali e cloud sono risorse complementari: il cloud può essere esperto consultabile tramite delega, non soltanto un fallback automatico.

## 3. Second Brain e Knowledge Base

### 3.1 Responsabilità

Il Second Brain deve curare e digerire materiale fornito dal proprietario; acquisire materiale esterno selezionato con criteri di qualità; estrarre e indicizzare informazioni; verificare affermazioni e conservarne fonti e provenienza; produrre sintesi, interpretazioni, ipotesi e conclusioni; individuare lacune, duplicazioni, contraddizioni, obsolescenza e connessioni; mantenere la storia dell'evoluzione della conoscenza.

La conoscenza non è un archivio statico né una raccolta indiscriminata di documenti. La qualità informativa è un requisito fondante dell'intero ecosistema.

### 3.2 Ciclo di conoscenza

Il flusso concettuale è: materiale grezzo → informazione estratta e indicizzata → conoscenza verificata, con fonti, provenienza e stato epistemico → sintesi, interpretazioni, ipotesi e conclusioni generate → consolidamento revisionabile nel Second Brain.

Il consolidamento non equivale a verità definitiva. Ogni conclusione resta revisionabile se emergono nuove prove o cambiano il contesto e le relazioni pertinenti.

Le informazioni devono essere organizzate sia gerarchicamente per temi sia reticolarmente tramite collegamenti trasversali. Il sistema deve poter rilevare dipendenze, analogie, contraddizioni e connessioni interdisciplinari.

### 3.3 Versionamento e manutenzione

L'evoluzione della conoscenza deve essere versionata: fonti aggiunte o superate, vecchie e nuove conclusioni, motivazioni, contraddizioni e dipendenze devono restare ricostruibili. Le modifiche sostanziali devono poter essere confrontate prima del consolidamento, senza sovrascrittura opaca.

Il sistema può individuare contenuti falsi, obsoleti, duplicati o contraddittori e proporre merge, sostituzione o eliminazione. **Ogni eliminazione richiede conferma esplicita**; la storia e le dipendenze vanno preservate.

Le decisioni e preferenze ricavate dalle conversazioni devono distinguere dichiarazioni esplicite, inferenze con confidenza e indizi, informazioni incerte o contraddittorie, decisioni superate o contestuali. Se una nuova affermazione confligge con una decisione precedente, il sistema deve chiedere se il proprietario abbia cambiato idea o se il contesto sia diverso. Non deve sovrascrivere automaticamente la decisione precedente.

### 3.4 Modello epistemico

La classificazione di un contenuto (fatto, interpretazione, modello teorico, ipotesi, previsione) va distinta dal suo grado di certezza. Le categorie sono utili ma revisionabili.

Per ogni affermazione rilevante vanno conservati, quando applicabili: provenienza e fonti; prove favorevoli e contrarie; assunzioni e limiti; indipendenza delle verifiche; stato (supportata, contraddetta, non verificabile o controversa); condizioni che potrebbero modificarne la valutazione.

La solidità di un fatto e quella delle conclusioni derivate da esso non sono la stessa cosa. Un fatto ben consolidato può acquisire nuove relazioni o un diverso significato in un contesto nuovo; le conclusioni derivate devono quindi essere riesaminabili separatamente.

### 3.5 Propagazione e revisione

La conoscenza consolidata può essere usata normalmente entro i limiti del suo ambito. Quella provvisoria può essere impiegata in esplorazioni e attività non critiche dichiarandone lo stato. Informazioni non verificate o contraddette non devono fondare decisioni importanti senza verifiche proporzionate.

Quando nuove prove modificano una conclusione, il sistema deve individuare automaticamente conoscenze, decisioni e attività dipendenti attraverso il grafo delle dipendenze. Deve stimare l'impatto e riesaminare ciò che serve, senza rifare indiscriminatamente tutto. Le modifiche conseguenti restano soggette alle autorizzazioni applicabili.

Risultati pratici inattesi possono innescare una revisione delle ipotesi teoriche, ma non ne dimostrano automaticamente la falsità. Occorre distinguere anomalia isolata, errore di misura/dati, circostanza imprevista, limite teorico ed evidenza ripetuta.

Le verifiche ordinarie devono cercare anche controprove, in misura proporzionata a importanza, incertezza e rischio. Conclusioni che resistono ripetutamente a verifiche indipendenti e seri tentativi di confutazione possono acquisire maggiore fiducia, senza diventare immutabili.

Se un conflitto fra verifiche indipendenti può essere risolto con un'indagine dal valore atteso ragionevole, il sistema può approfondire, consultare specialisti o convocare un Council. Se il conflitto resta irrisolto, deve conservare ipotesi concorrenti, prove pro/contro, assunzioni, ignoti e condizioni di revisione, senza forzare un consenso artificiale.

### 3.6 Apprendimento del contesto del proprietario

Il Second Brain deve costruire progressivamente una rappresentazione delle conoscenze e competenze del proprietario, distinguendo sapere applicato, conoscenza teorica, apprendimento in corso, lacune/prerequisiti e profondità desiderata. Non deve inferire una competenza stabile da un singolo risultato.

La comunicazione può adattare spiegazioni e prerequisiti al contesto osservato. Percorsi didattici, corsi ed esercizi proattivi restano disattivati salvo richiesta; non va trasformata ogni lacuna in un programma formativo.

## 4. Coordinamento, router e modello decisionale

### 4.1 Coordinatore globale

Il coordinatore è un livello di coordinamento dell'intero ecosistema, non un semplice sincronizzatore. Deve mantenere una rappresentazione globale e aggiornata di conoscenze e provenienza/affidabilità; modelli, agenti, strumenti, competenze e affidabilità per ruolo; progetti, obiettivi, task, dipendenze, priorità e risorse; relazioni operative e causali tra domini; decisioni, previsioni, risultati e opportunità.

I moduli possono mantenere archivi e responsabilità specifiche, ma devono condividere identità, riferimenti, versioni e interfacce sufficienti a preservare coerenza globale. Il coordinatore deve individuare connessioni e conseguenze che nessun singolo modulo vede.

Può proporre e, entro policy e deleghe, applicare aggiustamenti organizzativi graduati in base a importanza e dimensione. Può mettere in discussione ruoli, confini e gerarchie dei moduli. Le ristrutturazioni importanti vanno costruite e testate in ambiente sperimentale isolato, confrontate con la struttura stabile e sottoposte ad approvazione prima della sostituzione.

### 4.2 Router e decision model

Il router è uno dei pochi perni centralizzati del sistema decentralizzato-gerarchico. Non è un modello generativo che discute liberamente: opera attraverso un decision model e policy deterministiche.

Configurazione di riferimento dichiarata durante il grilling: **d1-omni-600M** come decision model primario e **d1-3B** come fallback primario. Il fallback d1-3B deve essere consultato prima di ricorrere ad altre strategie. Un ulteriore fallback più grande può essere valutato in futuro. Solo quando i fallback non bastano il router considera, secondo il caso, intervento umano, ricerca nella KB, ricerca web, Council o altri strumenti.

La confidenza dichiarata da un modello non prova che il compito rientri nelle sue competenze. Il router deve considerare prove esterne e affidabilità storica sul tipo di decisione. La memoria statistica per calibrare decisioni e soglie è distinta dalla KB generale.

Il router valuta inoltre decomposizione, delega, difficoltà, priorità, capacità, costi, contesto e risorse. Se non esiste una soluzione sufficientemente affidabile, può chiedere l'intervento umano.\n\nL'affidabilità deve essere distinta per modello/agente e per ruolo o tipo di attività: la competenza nella sintesi non implica competenza nel debugging. La valutazione parte da benchmark ufficiali, indici di qualità e analisi esterne; progressivamente incorpora l'esperienza d'uso reale, con campioni e risultati tracciabili. La confidenza dichiarata resta un dato da calibrare, non una prova.

## 5. Agenti, delega, preset e Council

### 5.1 Delega tramite summon

**summon** è il meccanismo universale previsto per delegare a modelli locali, cloud e, quando utile, anche a un'istanza dello stesso modello chiamante per una seconda opinione o un punto di vista indipendente.

Il router può scegliere automaticamente il destinatario. Un agente può anche invocare esplicitamente un destinatario e bypassare la selezione del router; questo bypass non supera policy, autorizzazioni, budget, limiti hardware o gerarchia.

Gli agenti possono chiamare altri agenti, skill, sub-agenti e recipe, anche ricorsivamente per attività secondarie, mantenendo il contesto principale circoscritto. Il chiamante riceve risultati strutturati, sintesi, prove e riferimenti, non necessariamente l'intero contesto del sub-task.

### 5.2 Preset

I parametri tecnici non devono essere richiesti all'utente a ogni invocazione. Preset versionati possono definire modello/versione, ruolo, parametri d'inferenza, contesto, strumenti, budget RAM/CPU/token/tempo/costo, criteri di qualità e fallback.

Il router seleziona e combina preset esistenti in funzione del compito. La capacità generativa di proporre nuove composizioni e ottimizzazioni deve esistere nell'ecosistema, ma non va attribuita al router decisionale in quanto tale.

### 5.3 Council e dissensi

Il Council è modulare e dinamico. Preset possono definire composizione, ruoli, criteri, strategia deliberativa e limiti di risorse. Può essere convocato per dissensi, review tecnica/architetturale, valutazione di ipotesi e risultati, critica di proposte, analisi dei rischi, autorizzazioni delegate e individuazione di punti ciechi.

Non va convocato per abitudine. Il router può fermare la deliberazione quando le prove sono sufficienti, anche se il preset prevede altri partecipanti. Può scegliere sequenza o parallelismo in base a RAM, CPU/GPU, compatibilità, batteria, temperatura e vantaggio concreto. Se la fattibilità del parallelismo è dubbia, preferire la sequenza.

Gli agenti possono tentare di risolvere autonomamente i dissensi confrontando prove, assunzioni, controesempi e verifiche indipendenti; il Council o un esperto cloud può intervenire quando il valore atteso lo giustifica. Il consenso numerico non è prova di correttezza.

Il Council può contestare decisioni precedenti se emergono prove nuove, contraddizioni dimostrabili, errori logici/fattuali o conseguenze che smentiscono previsioni. Deve motivare con evidenze, impatto e alternativa; non può annullare autonomamente decisioni o permessi riservati a livelli superiori.

Le deliberazioni e le previsioni devono essere conservate e confrontate con gli esiti, per valutare accuratezza, falsi consensi, bias, punti ciechi e affidabilità di modelli e composizioni, anche per ruolo.\n\nGli agenti possono apprendere localmente preferenze e modalità di collaborazione, segnalando al coordinatore inefficienze, ambiguità o conflitti. Il coordinatore riconcilia questi apprendimenti e mantiene un modello condiviso, senza cancellare differenze contestuali.

## 6. Autonomia, gerarchia e autorizzazioni

L'ecosistema è decentralizzato-gerarchico:
1. il proprietario mantiene decisioni strategiche e autorizzazioni ad alto impatto;
2. modelli/agenti superiori possono gestire autorizzazioni delegate entro policy e limiti espliciti;
3. agenti subordinati operano entro policy e deleghe ricevute;
4. policy globali inderogabili non possono essere aggirate da alcun agente.

L'iniziativa autonoma degli agenti è ammessa **a scalare**: possono proporre obiettivi, miglioramenti e attività non richiesti se coerenti con mandato e priorità. Il router decide se e come un agente possa estendere il lavoro o il mandato, secondo policy e gerarchia. Nessun agente può auto-concedersi privilegi o trasferire autorizzazioni che non possiede.

Ogni operazione che modifica lo stato richiede autorizzazione preventiva. L'eccezione è limitata a operazioni tassativamente reversibili e di altissima urgenza, indispensabili a contenere un danno immediato; richiede notifica immediata, motivazione, audit e verificabilità. Convenienza o beneficio non bastano.

In caso di conflitto autorizzativo, l'escalation segue la gerarchia fino al livello competente. Il proprietario interviene quando è coinvolta una policy fondamentale o una decisione riservata.

L'autonomia del coordinatore e degli agenti cresce in funzione di rischio, impatto, reversibilità e qualità delle prove. Le proposte non diventano automaticamente attività o nuove priorità.

## 7. Verifica e protezione dalle allucinazioni

La protezione dalle allucinazioni è una pipeline trasversale a tutte le produzioni e componenti, non un controllo confinato al router. Va applicata a cascata secondo il report anti-allucinazioni discusso durante il grilling.

Ogni agente deve almeno rispettare lo stato di verifica, mantenere la provenienza e non presentare come verificato ciò che non lo è. Non è necessario imporre a ogni agente lo stesso controllo approfondito: il router seleziona verificatori, strumenti e intensità in base a rischio e complessità.

I controlli possono essere applicati anche a risultati intermedi di agenti, sub-agenti e strumenti quando un errore è sensibile o può compromettere il lavoro o sprecare risorse. Segnali euristici leggeri (ad esempio probe di coerenza) indicano incertezza, ma non sostituiscono verifica fattuale.

La pipeline deve poter confrontare le affermazioni con KB e fonti esterne, cercare controprove e propagare lo stato di verifica insieme ai risultati. Le fonti vanno valutate considerando provenienza, autorevolezza, metodologia, indipendenza, conflitti d'interesse e riscontri contrari, mantenendo traccia di contraddizioni e revisioni.

La propagazione di risultati incerti può essere limitata a scalare: uso dichiarato in contesti a basso rischio, uso condizionato e verifiche nei casi intermedi, blocco come fondamento di decisioni ad alto rischio finché non si raggiunge affidabilità adeguata o interviene il livello autorizzato.

## 8. Evoluzione, test e laboratorio

L'ecosistema deve migliorare nel tempo non solo i modelli, ma anche orchestrazione, specializzazione, contesti, KB, skill, strumenti, memoria, verifica, Council e gestione delle risorse.

Il parco modelli deve poter evolvere e il sistema deve mantenersi informato su modelli, tecniche, strumenti e possibilità SOTA. L'aggiornamento informativo è continuo ma filtrato e distillato; la sperimentazione e l'adozione sono fasi distinte e subordinate ad analisi, policy, test e compatibilità con il dispositivo.

I preset si ottimizzano con entrambe le modalità: esperimenti controllati e comparabili; analisi dei risultati dell'uso quotidiano, con overhead ridotto.

La suite di regressione deve persistere nel tempo e crescere con le capacità verificate. Nuovi modelli, funzioni e casi d'uso non devono cancellare la storia dei test. Dataset, criteri, soglie, procedure e risultati sono versionati. Il confronto deve misurare qualità rispetto a risorse, senza perdere capacità precedenti.

Le ottimizzazioni incrementali, misurate, reversibili e non distruttive possono essere automatizzate dopo il superamento delle regressioni. Cambiamenti ampi o con impatto su capacità/costi/comportamento richiedono supervisione; modifiche strutturali o difficilmente reversibili richiedono approvazione. La distribuzione automatica di un preset che supera i test è ammessa in linea di principio; il rollout graduale è opportuno quando i test non rappresentano bene l'uso o il rischio è elevato.

Il monitoraggio in uso reale deve riutilizzare metriche già disponibili e mantenere basso l'overhead. In caso di peggioramento attendibile, il rollback automatico è ammesso se reversibile e senza perdita di dati/lavoro; il proprietario deve essere informato con causa, versione ripristinata ed evidenze.

Un laboratorio sperimentale deve restare separato dal sistema stabile. Le alternative architetturali possono essere costruite in branch/ambienti paralleli, confrontate con diff, test, benchmark e piani di migrazione. Cambiamenti di paradigma richiedono analisi comparativa e approvazione.

I metodi iniziali devono restare stabili abbastanza da creare una baseline confrontabile. In seguito metriche, benchmark, criteri e procedure possono essere messi in discussione e migliorati, preservando comparabilità storica e versionamento. La progettazione dei requisiti e il TDD sono pratiche trasversali; Spec Kit e il set di skill TDD considerato dal proprietario, incluso grill-me, sono riferimenti/metodi da valutare e mantenere aggiornati. La loro menzione non certifica installazione o attivazione nel runtime.

## 9. Offline-first e risorse

La disponibilità deve essere **offline-first**, mentre le capacità sono **online-enhanced**:
- le funzioni locali, la KB essenziale, i modelli locali e la gestione dei task devono continuare quando la rete manca;
- le attività che richiedono rete vengono accodate e riprese quando torna disponibile;
- modelli cloud, ricerca web, aggiornamenti e sincronizzazione ampliano le capacità online;
- il sistema deve mantenere un'esperienza coerente e non chiedere al proprietario di gestire manualmente la modalità online/offline.

Al ripristino della rete, la ripresa automatica è la direzione prevista, rispettando dipendenze, priorità e autorizzazioni. Il sistema notifica quando è realmente bloccato o serve una decisione, non per ogni passaggio.

Le informazioni offline per emergenze devono essere selezionate, verificate, datate e rapidamente consultabili; non devono diventare un accumulo casuale.

Il router deve adattare il carico a RAM, CPU/GPU, batteria, temperatura, stato di carica, Doze, disponibilità di rete e pattern d'uso del dispositivo. Attività pesanti di backend possono essere differite a finestre favorevoli; interfaccia e servizi leggeri necessari devono restare disponibili. Le regole invarianti del compito vanno separate dai pattern appresi sul dispositivo.

Il parallelismo è restrittivo: avviare più modelli non basta. Va usato solo se fattibile e se migliora il risultato complessivo; altrimenti esecuzione sequenziale.

## 10. Agenda, forecasting e dominio ermetico

L'agenda è interattiva e può ottimizzare impegni flessibili secondo priorità, scadenze, durata, spostamenti, energie, disponibilità e dipendenze. Un appuntamento dichiarato in data e ora precise è un vincolo fisso; un impegno già fissato ma rinegoziabile può essere spostato soltanto dopo proposta e autorizzazione.

La pianificazione pratica e quella ermetico-alchemica sono due dimensioni autonome. La dimensione pratica considera vincoli, priorità, risorse ed energie. La dimensione simbolica può considerare corrispondenze alchemiche, archetipiche, planetarie, metalliche, elementali e cicli temporali; orienta la pianificazione ma non prevale automaticamente sui vincoli pratici e non va presentata come prova scientifica di efficacia.

Il dominio spirituale/ermetico non si limita a oroscopi o almanacchi: può includere accompagnamento e dialogo, studio e interpretazione, confronto fra tradizioni e consulenza al team Agenda. I modelli specializzati possono contribuire con la loro competenza incorporata; ricerca e verifica delle fonti spettano anche a modelli generici o specialisti della ricerca. Nessun ruolo è esente da critica e verifica.

Il forecasting deve registrare previsioni prima degli esiti e confrontarle sistematicamente con i risultati reali. Deve esprimere intervalli e incertezza, con affidabilità distinta per dominio. Per le durate delle attività si parte da statistiche semplici; variabili contestuali si introducono soltanto se i dati sono sufficienti e migliorano la previsione. Errori previsionali vanno classificati per causa plausibile. Timestral.cpp è un candidato previsto per il ruolo di forecasting e summon specialistico, non una scelta di superiorità già verificata.

Le scelte dell'utente e gli esiti possono essere registrati in modo leggero per apprendere preferenze senza trasformarle in regole rigide. Se pianificazione pratica e simbolica confliggono, si cerca prima una soluzione conciliativa; se il compromesso è rilevante, si presentano alternative e motivazione.

## 11. Obiettivi, decisioni e opportunità

Il coordinatore deve mantenere una mappa trasversale di obiettivi espliciti, obiettivi latenti inferiti, progetti, task, dipendenze, conflitti e opportunità. Le inferenze devono mostrare indizi, confidenza e interpretazioni alternative e non diventare obiettivi espliciti senza conferma.

Deve rilevare tensioni tra obiettivi, discrepanze persistenti tra priorità dichiarate e scelte concrete, costi opportunità, effetti indiretti/cumulativi, sostenibilità e costi sommersi. Deve distinguere importanza, urgenza e salienza e può proporre gerarchie temporanee contestuali, senza cambiare permessi o priorità strategiche riservate al proprietario.

Le decisioni strategiche vanno versionate in misura proporzionale alla loro importanza. Quelle importanti conservano motivazioni, alternative e conseguenze previste; quelle strategiche anche scenari, prove e condizioni di revisione. Le decisioni superate o sospese restano nella storia.

Il sistema mantiene un **portafoglio di opportunità**: idee e direzioni non adottate sono conservate e rivalutate per potenziale, costo, compatibilità, dipendenze e momento opportuno. Non ogni opportunità diventa un task.

Il portafoglio viene riesaminato sia in base alle nuove informazioni dell'attività quotidiana sia attraverso aggiornamenti periodici sulle evoluzioni esterne (tecnologie, modelli, strumenti e condizioni). La ricerca esterna deve essere selettiva e distillata: panoramica, selezione, approfondimento e verifica secondo complessità, importanza e incertezza.

## 12. Git, stato operativo e decentralizzazione

Git è adatto a versionare codice, documentazione, decisioni, preset, scenari, esperimenti e alternative architetturali, consentendo branch, diff, test, review e rollback.

Non è stata presa una decisione definitiva che Git debba essere il database centrale della memoria o del coordinamento. Restano aperte architetture ibride nelle quali Git conserva artefatti e storia, mentre database/filesystem gestiscono stato dinamico e il coordinatore riconcilia identità, riferimenti e coerenza.

La decentralizzazione è desiderata quando i domini possono mantenere responsabilità e archivi propri, purché le informazioni correlate restino sincronizzabili e riconciliabili. Un coordinatore globale mantiene la visione d'insieme; logging e code devono ridurre la dipendenza dalla sua disponibilità continua.

VIVATLAS self-hostato su Termux è stato considerato un possibile mirror del catalogo e forse un hub per alcune informazioni, ma la sua idoneità e il suo ruolo non sono ancora decisi. Non vincolare l'architettura alla sua adozione.

## 13. Questioni ancora aperte

Il grilling non ha fissato tutte le scelte. Restano da valutare:
1. collocazione e hosting del coordinatore (servizio leggero sempre attivo sul Nord 4 o componente logico distribuibile);
2. ruolo definitivo di VIVATLAS e confini rispetto al coordinatore;
3. ripartizione esatta tra Git, database, filesystem e code per memoria e stato dinamico;
4. modello di propagazione della conoscenza provvisoria fra agenti, oltre ai principi di prudenza già concordati;
5. corpus, priorità e modalità di aggiornamento delle informazioni offline per emergenze;
6. metriche e soglie quantitative per affidabilità, regressione, rollback e autonomia;
7. composizioni e preset concreti di router, specialisti e Council, da validare sul dispositivo;
8. implementazione concreta della pianificazione ermetico-alchemica e relative fonti;
9. criteri di selezione e validazione di nuovi modelli, incluso Timestral.cpp.

Queste questioni non bloccano la direzione strategica e non vanno risolte prematuramente senza dati o necessità implementativa.

## 14. Criteri generali di qualità e cambiamento

Il sistema può contestare convinzioni, interpretazioni e obiettivi del proprietario quando esistono ragioni concrete: prove contrarie, errori logici, presupposti falsi, conseguenze inattese o alternative sensibilmente migliori. La critica deve essere proporzionata, motivata e accompagnata da evidenze e opzioni; non deve diventare contraddizione automatica o dibattito fine a sé stesso.\n\nOgni evoluzione sostanziale dovrebbe dimostrare un beneficio concreto rispetto allo scopo del prodotto; preservare le capacità già verificate; mantenere provenienza, versioni e motivazioni; distinguere fatti, inferenze, proposte e implementazioni; considerare costi, risorse, rischio, reversibilità e manutenzione; usare esperimenti isolati per cambiamenti importanti; superare test di regressione e verifiche proporzionate; rispettare la gerarchia di autorizzazione; rendere possibile rollback o revisione quando praticabile.

**Principio conclusivo:** Segretar IA deve essere un ecosistema capace di apprendere, verificare, contestare e riorganizzare sé stesso, ma non di autoattribuirsi autorità. La sua evoluzione deve restare tracciabile, misurabile, proporzionata e orientata all'utilità concreta per il proprietario.
