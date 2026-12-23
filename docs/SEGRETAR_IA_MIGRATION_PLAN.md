# Piano di transizione del progetto a Segretar IA

**Stato:** M0 superato; M1 completato; M2 documentale completato e integrato; M3–M5 ancora subordinati ai rispettivi gate  
**Data:** 19 dicembre 2026  
**Identità corrente:** Segretar IA  
**Forma breve:** Segretar  
**Stato della scelta:** identità documentale adottata; tempistiche del cutover infrastrutturale ancora da definire  
**Nome precedente:** Termoose (conservato per provenienza e compatibilità)

## 1. Scopo

Segretar IA è l'identità corrente del progetto; Termoose è il nome precedente conservato per provenienza e compatibilità. Il 19 dicembre 2026 l'utente ha autorizzato di procedere con le fasi preparatorie. M1 (inventario GitHub) e M2 (identità documentale) sono completati; M2 è stato integrato nella baseline attraverso il consolidamento F3. Lo slug GitHub `termoose` e gli identificatori tecnici restano invariati fino ai rispettivi gate M3–M5. La transizione è graduale, tracciabile e proporzionata: non è una riscrittura dell'ecosistema, non è una trasformazione in framework general-purpose e non richiede di rendere ogni componente configurabile per utenti esterni.

Il progetto resta personale, sviluppato prioritariamente per le esigenze, l'hardware e i flussi di lavoro del suo autore. La pubblicazione del codice consente ad altri di studiarlo e, se autorizzati dalla licenza applicabile, copiarlo o adattarlo; non introduce un obbligo di supporto, compatibilità universale o governance comunitaria.

La motivazione del nome comprende tre richiami: assistente personale che organizza e coordina; discrezione e controllo dei dati; identità autonoma non vincolata a un agente, modello o dispositivo specifico.

## 2. Identità e principi

- **Nome corrente del progetto:** Segretar IA.
- **Forma breve:** Segretar.
- **Nome precedente:** Termoose; resta nei riferimenti storici e negli identificatori tecnici non ancora migrati.
- **Tempistiche del cutover infrastrutturale:** da definire; l'identità documentale è aggiornata, mentre slug, package, API, percorsi, servizi e runtime restano invariati.
- **Natura:** ecosistema intelligente personale, non prodotto general-purpose.
- **Approccio:** local-first e controllo dell'utente sui dati; local-first non significa local-only e ogni flusso verso servizi remoti deve restare esplicito e governato.
- **Architettura:** componenti e agenti sostituibili quando utile, senza introdurre astrazioni speculative.
- **Priorità:** esigenze concrete dell'autore, affidabilità, privacy, verificabilità e semplicità operativa.

## 3. Stato dei repository durante la transizione

Nessun repository viene rinominato in questa tranche.

- `FrancescoCognome/termoose` resta il repository principale e la fonte di verità durante la transizione. Il nome del repository è un identificatore GitHub distinto dal nome del progetto.
- `FrancescoCognome/termoose-public` resta un repository indipendente per la pubblicazione selettiva di contratti ed esempi sintetici. Non diventa un mirror e non riceve trasferimenti automatici.
- **[OSSERVATO — 19 dicembre 2026]** Entrambi i repository risultano pubblici. Il proprietario ha precisato che la visibilità pubblica temporanea del repository principale è intenzionale e scelta da lui; non è un'anomalia e non va modificata. Questo piano non cambia la visibilità di nessuno dei due repository.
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

### M0 — Decisione sull'identità futura (SUPERATO)

- Segretar IA è l'identità corrente del progetto; Segretar è la forma breve.
- Termoose è il nome precedente; conservarlo nei riferimenti storici e negli identificatori tecnici non ancora migrati.
- La natura personale del progetto e il principio local-first restano invariati.
- La decisione sul nome non determina quando iniziare la migrazione.

**Esito:** decisione sull'identità futura acquisita. La pianificazione esecutiva e l'avvio della migrazione restano differiti e richiedono una successiva decisione.

### M1 — Inventario e mappa delle occorrenze (COMPLETATO — PERIMETRO GITHUB)

- Verificati repository principale e repository pubblico selettivo, visibilità, branch predefinito e alberi Git.
- Inventariati branch, PR aperte, catena documentale #175 → #192 e linea di implementazione #181.
- Eseguita code search paginata: 146 file con `Termoose`, 28 con `KAI_ROUTER_KEY`, 33 con `kai_router` e 42 con `TermSearch`; classificati identità visibile, identificatori tecnici, riferimenti infrastrutturali, upstream ed evidenza storica.
- Registrati i confini strutturali ambigui e la raccomandazione di riorganizzare in-place, senza creare un terzo repository.
- Rapporto completo: [Inventario M1 — repository e riferimenti](archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md).

**Limiti:** i risultati sono file-level e non equivalgono a una revisione semantica riga per riga. L'inventario del dispositivo/Termux non è incluso; i percorsi e i riferimenti locali richiedono una verifica separata. Nessuna sostituzione automatica è autorizzata.

### M2 — Identità documentale (COMPLETATO)

- Aggiornati README, visione, architettura, struttura repository, contratti, dipendenze, istruzioni dell'assistente e README dei sottosistemi.
- Adottata la continuità “Segretar IA, precedentemente Termoose”; riferimenti storici, nomi TAB e upstream restano invariati quando hanno valore di provenienza o identificatore tecnico.
- Aggiornati manifest e metadati del catalogo per identificare Segretar IA come progetto corrente; lo slug `termoose` resta il riferimento infrastrutturale.
- Aggiornate le istruzioni sulla visibilità: il repository principale è temporaneamente pubblico per scelta del proprietario, senza presumere che tale stato sia permanente.

**Gate:** la validazione della tranche M2 è stata completata con esito positivo. Questo piano conserva i risultati funzionali senza incorporare identificativi di esecuzione o riferimenti a head temporanee.

### M3 — Repository e riferimenti GitHub (ANALISI PRELIMINARE COMPLETATA; CUTOVER NON AUTORIZZATO)

- La code search sulla baseline `main` individua 19 file con l'URL completo `github.com/FrancescoCognome/termoose`, 42 file con il riferimento `FrancescoCognome/termoose` e 5 file con `termoose-public`. Sono risultati file-level: includono documenti storici, test e artefatti, quindi non tutti richiedono una modifica.
- Nella fotografia M1 del 19 dicembre il repository principale aveva 180 branch e 108 PR aperte e la catena documentale #175–#194 era ancora in bozza. Questi conteggi sono storici, non descrivono lo stato live; la baseline selettiva e la riconciliazione delle PR precedono qualsiasi cutover.
- **Raccomandazione preliminare:** mantenere lo slug `termoose` durante la riorganizzazione in-place e valutare una rinomina soltanto dopo la stabilizzazione della baseline. Non creare un terzo repository.
- `termoose-public` resta un repository indipendente e selettivo. Il suo ruolo non cambia e non riceve trasferimenti automatici.
- La decisione definitiva sullo slug resta aperta. Non modificare nome, descrizione, visibilità, remote, badge, URL, branch o PR senza un'autorizzazione specifica.

**Gate:** decisione esplicita sullo slug; inventario aggiornato dei riferimenti attivi; piano di aggiornamento dei remote e rollback; verifica della gestione GitHub delle PR/branch esistenti. Nessun cutover in questa fase.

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

1. Quando avviare la migrazione e quale finestra temporale assegnarle.
2. Slug definitivo del repository principale: rinomina del repository esistente o mantenimento dello slug `termoose`.
3. Ruolo e nome futuro di `termoose-public`; non è necessario deciderlo insieme al repository principale.
4. Licenza e diritti di riuso: decisione separata, non implicita nel cambio di nome.
5. Eventuali rinomine tecniche: da decidere soltanto dopo l'inventario e in base al beneficio concreto.

## 8. Stato della preparazione

L'identità corrente è Segretar IA e M1 e M2 sono completati; M2 documentale è integrato nella baseline attraverso il consolidamento F3. La raccomandazione derivata dall'inventario resta mantenere il repository principale e riorganizzarlo in-place, costruendo una baseline selettiva prima di decidere il cutover dello slug.

Restano invariati lo slug `termoose`, package, API, variabili, identificatori, branch storici, configurazioni e ambiente locale. Nessuna modifica a Termux/Android è stata eseguita. La decisione sullo slug e ogni modifica tecnica/runtime restano gate separati.
