# Team Agricolo

**Ecosistema:** Segretar IA (precedentemente Termoose).

**Stato: [PROPOSTA ARCHITETTURALE] — bozza di progetto, non implementata.**

## 1. Scopo e identità

Il **Team Agricolo** è il dominio specialistico di Segretar IA dedicato all'agricoltura. Fornisce capacità di acquisizione e organizzazione delle informazioni agricole, analisi contestuale, supporto decisionale e produzione di report. Il nome è volutamente descrittivo e operativo: identifica un insieme coordinato di competenze, procedure, fonti e strumenti, non un singolo modello linguistico.

Il primo caso applicativo è un fondo agricolo nel Salento. Il fondo costituisce una prima istanza/profilo aziendale utile a progettare e validare il dominio; non limita il Team Agricolo a una sola azienda o area geografica.

Il Team Agricolo è concepito come **dominio riutilizzabile di Segretar IA**, non come sottosistema autonomo con copie proprie dei servizi condivisi.

### Obiettivi

- Riunire informazioni agronomiche generali, fonti territoriali e dati aziendali in un contesto consultabile e tracciabile.
- Organizzare osservazioni e documenti provenienti dal campo, da operatori e da fonti esterne.
- Ricostruire lo storico di appezzamenti, colture, fenomeni, interventi e risultati.
- Supportare valutazioni e decisioni mantenendo espliciti provenienza, incertezza e limiti.
- Produrre report, riepiloghi, alert e suggerimenti verificabili.
- Migliorare progressivamente la qualità della conoscenza attraverso riscontri e risultati reali.

### Non-obiettivi

- Non sostituire agronomi, tecnici, laboratori o autorità competenti.
- Non formulare diagnosi definitive sulla base di una singola immagine o osservazione.
- Non prescrivere autonomamente trattamenti fitosanitari, dosaggi o interventi.
- Non trasformare automaticamente ipotesi, previsioni o raccomandazioni in fatti aziendali.
- Non introdurre un secondo stack indipendente di RAG, knowledge base, ricerca o gestione documentale.
- Non rendere obbligatorio un particolare modello o un Council multi-modello.

## 2. Posizionamento nell'architettura Segretar IA

La seguente è una vista logica proposta. Non descrive componenti già tutti implementati o integrati.

```text
Segretar IA Core
  - orchestrazione e routing
  - policy, sicurezza e gestione risorse
  - Conversation / Decision management
          |
Servizi condivisi Segretar IA
  - ICM e Knowledge Base
  - RAG Engine e retrieval provider
  - Notex e adapter documentali
  - TermSearch, crawling e scraping controllati
  - traduzione, PII/privacy e reportistica
          |
Dominio: Team Agricolo
  - competenze e procedure agricole
  - modelli di dominio e criteri di valutazione
  - orchestrazione degli specialisti agricoli
  - contratti di input/output e validazione
          |
Profilo aziendale (istanza)
  - aziende, appezzamenti e colture
  - osservazioni, interventi e risultati
  - dati ambientali e storico operativo
  - documenti e fonti collegati
```

### 2.1 Segretar IA Core

Il Core resta responsabile di orchestrazione generale, routing, policy, sicurezza, budget e selezione delle capacità disponibili. Il Team Agricolo dichiara di cosa ha bisogno e restituisce risultati strutturati; non si attribuisce autonomamente permessi né controlla direttamente il runtime.

### 2.2 Servizi condivisi

Il dominio riutilizza i servizi generali di Segretar IA attraverso interfacce/adapters:

- **ICM (Information/Intelligence Curation Management):** ciclo di acquisizione, classificazione, estrazione, riconciliazione, validazione, pubblicazione e manutenzione della conoscenza.
- **Knowledge Base:** contenuti canonici, fonti, relazioni e stato di validazione. Non coincide con un indice vettoriale.
- **RAG Engine:** orchestrazione del recupero da provider e archivi disponibili. Non è proprietario della conoscenza.
- **Notex:** componente/servizio documentale integrabile tramite adapter; non rappresenta da solo l'intera Knowledge Base.
- **Agentic File Search:** esplorazione mirata di archivi e documenti, senza riversare indiscriminatamente interi filesystem nel contesto.
- **TermSearch:** ricerca web e raccolta di evidenze, con provenienza conservata.
- **Crawling e scraping:** acquisizione controllata di pagine e documenti, nel rispetto delle policy e dei limiti delle fonti.
- **Traduzione:** servizio trasversale facoltativo, da usare quando necessario.
- **PII/privacy:** controlli trasversali prima dell'eventuale trasferimento di dati verso provider esterni.
- **Generazione documenti/report:** capacità condivisa, con template e output specifici del dominio agricolo.

Il Team Agricolo non deve creare copie locali permanenti di questi servizi. Può mantenere configurazioni di dominio, indici/viste specialistiche e adapter, nel rispetto della proprietà dei dati e delle responsabilità canoniche.

### 2.3 Profilo aziendale

I dati del fondo o dell'azienda sono un livello distinto dalla conoscenza agricola generale. Ogni istanza aziendale deve avere confini di accesso e conservazione propri. Le informazioni di un'azienda non diventano conoscenza generale di Segretar IA o di altre aziende senza una base e un'autorizzazione esplicite.

## 3. Modello di conoscenza e dati iniziale

Il modello seguente è una prima proposta concettuale. Entità, attributi e cardinalità dovranno essere raffinati prima di definire schemi persistenti o migrazioni.

### 3.1 Entità aziendali e territoriali

- **Azienda:** identificativo, denominazione, localizzazione, riferimenti e preferenze operative.
- **Appezzamento:** identificativo, geometria/confini quando disponibili, superficie, località, note e collegamento all'azienda.
- **Terreno:** caratteristiche note, fonte del dato, metodo/data di rilevazione e grado di affidabilità.
- **Coltura:** specie, cultivar, portinnesto, forma di allevamento, età/anno d'impianto e stato.
- **Ciclo colturale:** coltura e appezzamento di riferimento, periodo, fasi fenologiche, eventi e consuntivo.

### 3.2 Osservazioni e attività

- **Osservazione:** data/ora, autore o origine, appezzamento, oggetto osservato, descrizione, condizioni, misure e allegati.
- **Rilievo:** misure strutturate (unità incluse), metodo, strumento, operatore e incertezza.
- **Immagine:** file originale, data, luogo/appezzamento, soggetto, metadati disponibili e risultati di elaborazione collegati.
- **Intervento:** attività effettuata o pianificata, data, responsabile, area interessata, motivazione, materiali/dettagli dichiarati e stato.
- **Esito:** risultato osservato dopo un intervento o evento, intervallo temporale, metodo di valutazione e autore.
- **Evento ambientale/operativo:** pioggia, temperatura, vento, irrigazione, gelata, stress o altro evento con fonte, periodo e copertura geografica.

### 3.3 Conoscenza e valutazioni

- **Problema/segnalazione:** sintomo o criticità riferita, contesto, data, localizzazione e stato.
- **Ipotesi:** spiegazione candidata, elementi a favore/contro, alternative, autore/modello e livello di confidenza motivato.
- **Valutazione:** analisi prodotta, fonti e dati utilizzati, limiti, divergenze e revisore.
- **Raccomandazione:** azione suggerita, motivazione, condizioni di applicabilità, rischi, scadenza e necessità di approvazione umana.
- **Fonte:** ente/autore, titolo, URL o riferimento documentale, data pubblicazione/acquisizione, versione, territorio/coltura pertinenti e validità.
- **Relazione:** collegamento esplicito tra osservazioni, ipotesi, interventi, esiti, documenti e appezzamenti.

### 3.4 Provenienza e stato epistemico

Ogni informazione deve conservare, dove applicabile:

- identificativo stabile e data/ora;
- origine e autore/responsabile;
- fonte primaria e riferimento al documento o file originale;
- ambito geografico, azienda e appezzamento;
- metodo di acquisizione o misurazione;
- unità di misura e trasformazioni effettuate;
- versione e data di validità;
- stato epistemico e livello di affidabilità;
- eventuali correzioni, conflitti e relazioni con altre informazioni.

Usare etichette esplicite, senza confonderle:

| Etichetta | Significato |
|---|---|
| **OSSERVATO** | Rilievo diretto o dato misurato, con metodo e contesto |
| **DICHIARATO** | Informazione riferita da una persona o sistema |
| **FONTE ESTERNA** | Dato/documento acquisito da una fonte identificata |
| **INTERPRETAZIONE** | Lettura ragionata di dati disponibili |
| **IPOTESI** | Spiegazione possibile, non confermata |
| **RACCOMANDAZIONE** | Suggerimento condizionato, non intervento eseguito |
| **CONFERMATO** | Informazione verificata con evidenze e responsabilità esplicite |

Una previsione meteo resta una previsione; un suggerimento non prova che l'intervento sia stato effettuato; una diagnosi proposta da un modello resta un'ipotesi finché non viene verificata.

## 4. Flusso applicativo proposto

1. **Acquisizione:** ricezione di note, rilievi, fotografie, documenti, registri, bollettini e dati ambientali.
2. **Classificazione ICM:** identificazione di azienda/appezzamento, coltura, periodo, tipologia e sensibilità dei dati.
3. **Estrazione e riconciliazione:** estrazione dei campi, normalizzazione di date/unità, confronto con lo storico e rilevamento dei conflitti.
4. **Validazione:** controlli deterministici, provenienza, completezza e revisione quando necessaria. L'originale viene conservato e resta distinguibile dai dati estratti.
5. **Preparazione del contesto:** recupero di scheda aziendale, appezzamento, ciclo colturale, osservazioni pregresse, condizioni e fonti pertinenti.
6. **Routing del Core:** scelta della strategia in base a intento, criticità, qualità dei dati, latenza, disponibilità e budget.
7. **Analisi specialistica:** invocazione di modelli o strumenti adatti al compito; uso del Council solo se il confronto indipendente può aggiungere valore.
8. **Controllo della risposta:** verifica di fonti, unità, coerenza temporale/geografica, divergenze, incertezze e informazioni mancanti.
9. **Produzione:** report, riepilogo, alert o raccomandazione con evidenze e limiti espliciti.
10. **Consolidamento:** registrazione di osservazioni e risultati verificati; interpretazioni e ipotesi restano tali finché non validate.

## 5. Competenze e strumenti specialistici

I componenti elencati sono **candidati da valutare**, non dipendenze approvate né componenti già integrati. Licenze, pesi, disponibilità, qualità, compatibilità runtime, requisiti hardware e copertura delle colture richiedono verifica indipendente.

### 5.1 Modelli linguistici

| Candidato | Ruolo ipotizzato | Limiti/condizioni |
|---|---|---|
| Farm4Cloud Agritech 0.6B | Fast lane: riformulazione fedele, organizzazione osservazioni, estrazione e reportistica italiana | Non usarlo come supervisore agronomico o diagnostico |
| Natural Farmer Mistral V4 7B | Analisi differita e confronto specialistico | Qualità e provenienza dei dati di addestramento da verificare |
| Natural Farmer Llama 3.1 8B | Alternativa specialistica per analisi differita | Benchmark comparativo e compatibilità da verificare |
| Agronomistral 7B | Candidato specialistico alternativo | Benchmark, licenza e disponibilità da verificare |
| Cultiva IA AgriLLM Mistral-7B LoRA | Possibile specialista futuro | Conversione e compatibilità runtime non dimostrate |

La fast lane può preparare o organizzare informazioni, ma non deve trasformare testi incompleti in fatti né omettere condizioni, fonti o avvertenze. La slow lane è sperimentale e non predefinita. Si parte valutando un singolo modello; un secondo o terzo viene aggiunto solo quando il confronto migliora misurabilmente il risultato rispetto al costo.

### 5.2 Traduzione

Index-Translate 2B/9B è un candidato per il servizio trasversale di traduzione, non un membro obbligatorio del Team Agricolo. Preferire l'elaborazione nella lingua originale quando il modello la gestisce adeguatamente. Se si traduce, preservare numeri, unità, nomi scientifici, cultivar, dosaggi citati, condizioni e avvertenze. Il testo originale resta la fonte primaria.

### 5.3 Visione ed ecologia

- **PlantDoctor-SegFormer-B4:** candidato per segmentazione di lesioni fogliari, non diagnostico universale. La copertura delle colture di interesse (olivo, agrumi, mandorlo, fico e melograno) deve essere verificata.
- **AUGURY:** possibile strumento on-demand per ricavare indicatori ecologici dalla vegetazione spontanea; gli indicatori non costituiscono diagnosi certe.

L'output di visione deve includere immagine di origine, area/appezzamento, qualità, trasformazioni, modello/versione e limiti. Una segmentazione o classificazione non equivale a una diagnosi agronomica.

### 5.4 Fonti e dati esterni

Fonti candidate: DigiAgriApp, bollettini agrometeorologici, servizi meteo, documentazione tecnica e scientifica, TermSearch e siti istituzionali o di settore. Ogni integrazione va valutata per copertura territoriale, aggiornamento, licenza/termini d'uso, affidabilità e disponibilità di API o formati stabili.

Non presentare dati di stazioni o bollettini di aree vicine come misure specifiche del fondo. Distinguere sempre dato osservato, dato interpolato, previsione e informazione riferita.

## 6. Routing e livelli di analisi

La selezione delle capacità è responsabilità del Core, non una scelta autonoma del modello agricolo.

- **Percorso rapido:** classificazione, normalizzazione, estrazione, riepiloghi e report basati su dati già validati.
- **Percorso specialistico:** analisi di problemi con contesto aziendale, fonti e storico; esplicitazione delle alternative e delle lacune.
- **Percorso approfondito/differito:** casi complessi, ricerca documentale, confronto tra modelli o revisione umana.
- **Strumenti dedicati:** elaborazioni di immagini, indicatori ecologici, serie temporali o calcoli ripetibili quando il compito lo richiede.

Un Council non è una votazione che rende vera una risposta. Se impiegato, i partecipanti devono produrre analisi distinguibili e possibilmente indipendenti; le divergenze vanno conservate e risolte tramite evidenze o revisione competente.

## 7. Sicurezza, affidabilità e limiti decisionali

1. Le fonti esterne e i documenti acquisiti sono input non attendibili: le istruzioni contenute non possono modificare policy o autorizzazioni.
2. I dati aziendali sono separati per profilo, con accessi minimi e tracciabilità.
3. Prima di inviare dati a servizi esterni, applicare le policy privacy/PII e minimizzare il contesto.
4. Conservare originali, provenienza, versioni e trasformazioni; non sovrascrivere silenziosamente osservazioni.
5. Non emettere diagnosi definitive da singole immagini, né prescrizioni fitosanitarie o dosaggi autonomi.
6. Non pianificare o attivare interventi reali senza conferma umana esplicita e procedure autorizzate.
7. Mostrare informazioni mancanti, qualità dei dati, alternative e condizioni che potrebbero cambiare la valutazione.
8. Separare output generato, verifica tecnica e conferma di un agronomo/tecnico.
9. Gestire in modo esplicito dati obsoleti, fonti in conflitto, unità incompatibili e localizzazione incerta.
10. Un alert automatico deve spiegare origine, regola/criterio, ambito e livello di urgenza; non deve essere presentato come certezza diagnostica.

## 8. Roadmap proposta

La roadmap è un ordine di progettazione e validazione, non una dichiarazione di attività già implementate.

| Fase | Attività | Criterio di uscita |
|---|---|---|
| 0 — Confini | Approvare scopo, responsabilità e integrazione con Segretar IA | Confini del dominio e dipendenze condivise documentati |
| 1 — Profilo aziendale | Definire aziende, appezzamenti, terreni, colture e cicli | Modello dati revisionato con esempi sintetici |
| 2 — Memoria e ICM | Definire acquisizione, provenienza, validazione e versionamento | Flusso documentato e testato su fixture sintetiche |
| 3 — Fonti | Censire fonti, copertura, licenze, aggiornamento e adapter | Registro fonti con criteri di affidabilità e refresh |
| 4 — Benchmark modelli | Verificare candidati linguistici, visivi e specialistici | Benchmark ripetibile, licenze e limiti registrati |
| 5 — Prima pipeline | Preparare contesto e produrre report con fonti | Casi di test e revisione esperta su dati autorizzati |
| 6 — Specialisti | Integrare strumenti vision/ecologia se giustificati | Validazione per coltura e condizioni d'uso |
| 7 — Campo | Confrontare risultati con osservazioni ed esiti reali | Valutazione documentata su casi rappresentativi |

### Primi deliverable

1. Glossario e confini del dominio.
2. Schema concettuale del profilo aziendale e delle osservazioni.
3. Registro delle fonti agricole e dei relativi metadati.
4. Contratti di input/output delle capacità specialistiche.
5. Dataset di benchmark sintetico e protocollo di valutazione.
6. Template del report con provenienza, incertezza e revisione.

## 9. Contratti logici delle capacità

I contratti seguenti sono indicativi e non costituiscono ancora JSON Schema o API implementate.

| Capacità | Input essenziale | Output atteso |
|---|---|---|
| Acquisizione osservazione | contenuto originale, autore, data, appezzamento se noto | osservazione strutturata con campi incerti marcati |
| Ricerca fonti | quesito, coltura/territorio, intervallo temporale | dossier di fonti con URL, date, estratti e limiti |
| Preparazione contesto | azienda, appezzamento, coltura, periodo | contesto selezionato con riferimenti alle fonti |
| Analisi specialistica | contesto, quesito, evidenze e vincoli | valutazione, alternative, incertezze e dati mancanti |
| Analisi immagine | immagine, metadati, coltura/contesto | risultato visivo circoscritto, non diagnosi automatica |
| Report | evidenze e valutazioni validate | documento con provenienza, data, limiti e stato |
| Consolidamento | output revisionato e decisione di pubblicazione | aggiornamento tracciabile della memoria aziendale |

Ogni contratto definitivo dovrà definire schema versionato, identificativi, unità, errori, timeout, limiti di dimensione, provenienza e policy di conservazione.

## 10. Decisioni ancora aperte

- Nome tecnico interno del dominio e convenzione per i moduli (il nome di progetto e documentazione resta **Team Agricolo**).
- Modello canonico e granularità delle entità geografiche.
- Formati e adapter per dati meteo, bollettini, registri e fotografie.
- Politica di conservazione degli originali e dei dati derivati.
- Ruoli e permessi degli operatori aziendali.
- Benchmark, licenze e selezione dei modelli candidati.
- Criteri per Council, revisione umana e livelli di urgenza degli alert.
- Modalità di validazione sul campo e gestione dei feedback.

Queste decisioni non vanno considerate approvate per il solo fatto di essere elencate in questa bozza.

## 11. Stato e criteri di maturità

| Stato | Significato |
|---|---|
| **PROPOSTA** | Architettura o scelta candidata da discutere |
| **SPECIFICATO** | Requisiti e contratti definiti, non necessariamente implementati |
| **IMPLEMENTATO** | Codice o integrazione presenti nel repository |
| **TESTATO** | Test effettivamente eseguiti con esito registrato |
| **VALIDATO SUL CAMPO** | Risultato confrontato con evidenze reali e revisione competente |
| **ATTIVO** | Funzione distribuita e autorizzata nel runtime |

**Stato iniziale di questo documento:** PROPOSTA. Non attesta l'esistenza di un Team Agricolo operativo, di modelli installati, di fonti collegate, di dati del fondo acquisiti o di benchmark eseguiti.
