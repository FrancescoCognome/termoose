# Valutazione della possibile transizione del progetto a Segretar IA

**Stato:** PROPOSTA OPERATIVA — prima tranche documentale  
**Data:** 19 dicembre 2026  
**Nome candidato preferito:** Segretar IA  
**Forma breve candidata:** Segretar  
**Stato della scelta:** preferenza dell'utente, non ratificata come nome definitivo  
**Nome attuale:** Termoose

## 1. Scopo

**Segretar IA** è l'opzione che attualmente convince di più l'utente per una possibile identità futura. La scelta non è ancora ratificata: **Termoose resta il nome attuale** durante la valutazione. L'eventuale transizione dovrà essere graduale, tracciabile e proporzionata: non è una riscrittura dell'ecosistema, non è una trasformazione in framework general-purpose e non richiede di rendere ogni componente configurabile per utenti esterni.

Il progetto resta personale, sviluppato prioritariamente per le esigenze, l'hardware e i flussi di lavoro del suo autore. La pubblicazione del codice consente ad altri di studiarlo e, se autorizzati dalla licenza applicabile, copiarlo o adattarlo; non introduce un obbligo di supporto, compatibilità universale o governance comunitaria.

La motivazione del nome comprende tre richiami: assistente personale che organizza e coordina; discrezione e controllo dei dati; identità autonoma non vincolata a un agente, modello o dispositivo specifico.

## 2. Identità e principi

- **Nome candidato preferito:** Segretar IA.
- **Forma breve candidata:** Segretar.
- **Nome attuale:** Termoose; la scelta definitiva del nuovo nome resta da ratificare.
- **Natura:** ecosistema intelligente personale, non prodotto general-purpose.
- **Approccio:** local-first e controllo dell'utente sui dati; local-first non significa local-only e ogni flusso verso servizi remoti deve restare esplicito e governato.
- **Architettura:** componenti e agenti sostituibili quando utile, senza introdurre astrazioni speculative.
- **Priorità:** esigenze concrete dell'autore, affidabilità, privacy, verificabilità e semplicità operativa.

## 3. Stato dei repository durante la transizione

Nessun repository viene rinominato in questa tranche.

- `FrancescoCognome/termoose` resta il repository principale e la fonte di verità durante la transizione. Il nome del repository è un identificatore GitHub distinto dal nome del progetto.
- `FrancescoCognome/termoose-public` resta un repository indipendente per la pubblicazione selettiva di contratti ed esempi sintetici. Non diventa un mirror e non riceve trasferimenti automatici.
- **[OSSERVATO — 19 dicembre 2026]** Entrambi i repository risultano pubblici al momento della verifica live. Questo piano non modifica la loro visibilità.
- La scelta futura tra rinominare il repository principale e creare un nuovo repository è rinviata alla conclusione dell'inventario dei riferimenti e delle dipendenze GitHub. Si privilegerà la soluzione più semplice che preservi cronologia, PR aperte e collegamenti esistenti.
- Nessuna licenza viene aggiunta o modificata in questa tranche. La visibilità pubblica e la possibilità tecnica di effettuare un fork non concedono, da sole, diritti generali di riuso, modifica o redistribuzione: l'eventuale licenza dovrà essere una decisione esplicita separata.

Le PR già aperte e le loro dipendenze non vengono retargettate o riscritte per effetto del cambio di nome.

## 4. Classificazione dei riferimenti a Termoose

Prima di qualsiasi sostituzione si dovranno inventariare le occorrenze e assegnarle a una delle seguenti categorie:

1. **Identità visibile:** titoli, descrizioni, README, documentazione introduttiva, prompt e testi destinati all'utente. Da aggiornare progressivamente a Segretar IA.
2. **Identificatori tecnici interni:** nomi di package, moduli, directory, variabili d'ambiente, chiavi di configurazione, nomi di servizio e identificatori usati da script. Da mantenere finché la rinomina non produce un beneficio concreto e sono disponibili compatibilità e test.
3. **Riferimenti infrastrutturali:** URL GitHub, remote Git, badge CI, link, riferimenti a branch/PR e riferimenti incrociati. Da aggiornare soltanto dopo la decisione sullo slug dei repository e una verifica dei redirect.
4. **Dipendenze e progetti esterni:** Goose, Mercury Agent, HarnessMM, TermSearch e altri upstream mantengono nome, repository e ciclo di vita propri. Non vanno rinominati come se fossero componenti proprietari.
5. **Evidenza storica:** audit datati, cronologie, decisioni superate, log e snapshot conservano la denominazione originale quando serve alla provenienza. Si aggiungono riferimenti al nuovo nome solo quando chiariscono la continuità.
6. **Deployment e dati locali:** percorsi Termux, nomi di processi, servizi, directory, shortcut e configurazioni del dispositivo sono fuori dalla prima tranche. Nessuna modifica senza verifica locale, piano di rollback e autorizzazione esplicita.

È vietata la sostituzione globale indiscriminata di `Termoose`, `termoose`, `kai` o altri identificatori.

## 5. Fasi di migrazione

### M0 — Valutazione e ratifica dell'identità candidata

- Registrare Segretar IA come opzione preferita e Segretar come forma breve candidata.
- Mantenere Termoose come nome attuale del progetto e identificatore dei repository.
- Conservare la natura personale del progetto e il principio local-first.
- Non aggiornare l'identità visibile corrente prima della ratifica esplicita.

**Gate:** conferma esplicita del nome e del perimetro. Fino ad allora il piano resta una proposta e non produce rinomine.

### M1 — Inventario e mappa delle occorrenze

- Cercare le occorrenze di Termoose/termoose nei due repository e nei riferimenti GitHub pertinenti.
- Classificarle secondo la sezione 4.
- Identificare i nomi tecnici che devono restare compatibili, inclusi entrypoint, variabili d'ambiente, percorsi e configurazioni.
- Individuare i collegamenti esterni e le PR aperte che dipendono dagli slug correnti.

**Gate:** inventario completo e classificato; nessuna modifica automatica basata su una semplice ricerca testuale.

### M2 — Identità documentale (solo dopo M0)

- Aggiornare in modo coordinato visione, README, architettura, indici, prompt e documentazione introduttiva soltanto dopo la ratifica M0.
- Esplicitare la continuità: “Segretar IA, precedentemente Termoose” dove serve a mantenere comprensibili i riferimenti storici.
- Non riscrivere audit storici né dichiarare implementate capacità che restano proposte o non verificate.
- Aggiornare manifest, catalogo documentale, link e test di coerenza.

**Gate:** documentazione coerente, link validi e CI pertinente superata.

### M3 — Repository e riferimenti GitHub

- Valutare se rinominare il repository principale esistente, preservandone cronologia e PR, oppure mantenere lo slug storico.
- Valutare separatamente il ruolo e l'eventuale nome del repository dei contratti pubblici.
- Aggiornare remote, badge, URL e riferimenti solo dopo una decisione esplicita.
- Non copiare cronologie, branch o directory tra repository.

**Gate:** mappa delle dipendenze GitHub, piano di aggiornamento dei remote e rollback documentato.

### M4 — Identificatori software

- Valutare soltanto le occorrenze tecniche per cui la rinomina riduce ambiguità o debito reale.
- Mantenere alias o compatibilità temporanea per i nomi già usati da configurazioni, script e integrazioni.
- Aggiornare test, esempi, documentazione, manifest e procedure insieme al codice.
- Non rinominare upstream, API esterne o identificatori stabili di contratti senza necessità dimostrata.

**Gate:** test di regressione e compatibilità superati; nessuna dipendenza residua non classificata.

### M5 — Ambiente locale e runtime

- Considerare eventuali rinomine di percorsi, directory, servizi o shortcut soltanto dopo l'inventario sul dispositivo.
- Preparare backup, preflight, verifica post-operazione e rollback.
- Procedere una modifica per volta, con autorizzazione esplicita.

**Gate:** autorizzazione specifica e prova locale. La CI Linux non certifica Termux o Android.

### M6 — Chiusura della transizione

- Verificare che i riferimenti visibili correnti usino Segretar IA.
- Conservare i riferimenti Termoose necessari a cronologia, compatibilità e provenienza.
- Aggiornare la documentazione di stato senza dichiarare completate fasi non verificate.

## 6. Vincoli non negoziabili

- Nessun merge automatico e nessuna modifica diretta a `main`.
- Nessun trasferimento automatico tra repository.
- Nessuna pubblicazione di dati personali, dati del dispositivo, percorsi locali, configurazioni runtime, log, report, credenziali, token, database, backup o cronologia privata.
- Nessuna modifica a Termux, Android o dati locali in questa fase.
- Nessuna attivazione di polling, dispatch, esecuzione remota, Goose o Mercury per effetto della migrazione del nome.
- I gate di sicurezza e le autorizzazioni operative restano indipendenti dal cambio di identità.
- Ogni fase deve distinguere proposta, modifica implementata, test eseguito e verifica conclusa.

## 7. Decisioni ancora aperte

1. Ratifica definitiva del nome Segretar IA e della forma breve Segretar; fino ad allora Termoose resta l'identità corrente.
2. Slug definitivo del repository principale: rinomina del repository esistente o mantenimento dello slug `termoose`.
3. Ruolo e nome futuro di `termoose-public`; non è necessario deciderlo insieme al repository principale.
4. Licenza e diritti di riuso: decisione separata, non implicita nel cambio di nome.
5. Eventuali rinomine tecniche: da decidere soltanto dopo l'inventario e in base al beneficio concreto.

## 8. Prima tranche prevista

La prima tranche è esclusivamente documentale e di inventario. Non cambia codice applicativo, contratti, API, nomi di package, repository, branch, remote Git, configurazioni o ambiente locale.

Il primo risultato richiesto è una mappa verificabile delle occorrenze e delle dipendenze; soltanto dopo si potrà scegliere l'ordine più semplice per aggiornare la documentazione visibile.
