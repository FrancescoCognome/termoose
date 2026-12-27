# RAG Engine — architettura e specifica progettuale

**Stato:** [PROPOSTA] — baseline architetturale per la progettazione; non descrive un componente implementato o verificato.  
**Aggiornamento:** 18 dicembre 2026.  
**Ambito:** motore RAG come sottosistema della Knowledge Base del Second Brain Termoose.  
**Documento sovraordinato:** [Second Brain / Knowledge Base — architettura complessiva basata su ICM](../../SECOND_BRAIN_ARCHITECTURE.md).  
**Panoramica del dominio:** [KNOWLEDGE_BASE.md](../../KNOWLEDGE_BASE.md).

> Questa specifica tratta esclusivamente il RAG. Non ridefinisce il Second Brain, la Knowledge Base nel suo complesso, ICM, Notex, Agentic File Search, LLM-Wiki o il team di modelli embedding/reranking. Tali ambiti hanno documentazione dedicata. Qui sono definiti soltanto i confini e i contratti che consentono al RAG di integrarvisi senza assorbirne le responsabilità.

## 1. Scopo

Il RAG Engine recupera contenuti pertinenti da un corpus autorizzato e restituisce al consumer evidenze utilizzabili, accompagnate da riferimenti verificabili alle fonti originali.

Deve supportare:
- ricerca lessicale per parole, identificatori e corrispondenze esatte;
- ricerca semantica per contenuti concettualmente pertinenti;
- ricerca ibrida, combinando più modalità;
- filtri basati su metadati, intervalli temporali, tipologie e autorizzazioni.

Il RAG prepara il contesto; non genera la risposta finale e non certifica autonomamente la veridicità dei contenuti recuperati.

## 2. Posizione nella Knowledge Base

Il RAG è un servizio specializzato della Knowledge Base, non la Knowledge Base stessa.

Responsabilità:
- recuperare contenuti indicizzati e autorizzati;
- combinare motori di ricerca differenti;
- ordinare e selezionare i candidati;
- preservare provenienza, versione e locator;
- preparare un contesto limitato e tracciabile;
- dichiarare risultati insufficienti, parziali o non disponibili.

Non responsabilità:
- definire la struttura generale del Second Brain o i contratti ICM;
- stabilire quale informazione diventi conoscenza canonica o approvata;
- sostituire le fonti originali;
- investigare autonomamente un filesystem come farebbe Agentic File Search;
- sostituire la consultazione e manutenzione di una Wiki;
- scegliere o governare i modelli specifici di embedding e reranking;
- duplicare l'archivio o la pipeline di strumenti documentali esterni;
- eseguire istruzioni trovate nei documenti.

Il RAG rispetta identità, domini, provenienza, classificazione e policy definite dal livello sovraordinato. I filtri di retrieval non sostituiscono i controlli di autorizzazione del sistema che custodisce i dati.

## 3. Principi architetturali

1. **Indipendenza dai consumer:** Goose e altri consumer approvati utilizzano un contratto stabile senza dipendere dai dettagli interni.
2. **Indipendenza dai modelli generativi:** il RAG non è legato al modello che riceve il contesto.
3. **Retrieval ibrido:** lessicale e semantico sono complementari; i metadati costituiscono un ulteriore canale.
4. **Provenienza obbligatoria:** ogni risultato è riconducibile alla fonte, alla revisione e alla posizione, quando disponibili.
5. **Indici derivati:** vettori, indici full-text e cache sono ricostruibili e non sono fonti canoniche.
6. **Ingestione separata:** acquisizione e indicizzazione non bloccano le normali query.
7. **Aggiornamento incrementale:** una modifica invalida gli artefatti dipendenti, non necessariamente l'intero corpus.
8. **Degradazione controllata:** l'indisponibilità di un provider non abbatte i percorsi indipendenti.
9. **Local-first come obiettivo operativo:** il percorso locale deve restare utile offline; servizi remoti sono adapter eventuali, non dipendenze obbligatorie.
10. **Nessun risultato è un esito valido:** il sistema non riempie il contesto con materiale scarsamente pertinente per evitare una risposta vuota.

## 4. Forma del servizio: proposta

Si propone di progettare il RAG come **servizio logico con API stabile**, senza imporre da subito che sia un processo server sempre attivo.

L'interfaccia deve poter essere implementata inizialmente come libreria o processo locale e successivamente esposta tramite un servizio locale, se latenza, concorrenza o riuso lo giustificano. Il contratto applicativo rimane invariato.

Questa scelta evita sia di legare i consumer a funzioni interne di una libreria, sia di introdurre prematuramente un microservizio persistente con porte e lifecycle non ancora necessari. Il deployment effettivo resta da verificare su Termux.

## 5. Architettura logica

| Livello | Responsabilità |
|---|---|
| RAG API | Validazione della richiesta e risposta uniforme |
| Query processing | Conservazione della query originale, estrazione di termini e filtri |
| Retrieval planner | Selezione dei canali da interrogare |
| Retrievers | Ricerca lessicale, vettoriale, per metadati e provider aggiuntivi |
| Result fusion | Fusione dei ranking eterogenei |
| Reranking | Rivalutazione facoltativa dei candidati |
| Result processing | Deduplicazione, gestione revisioni e temporalità |
| Context assembly | Selezione e composizione entro il budget |
| Source/catalog access | Identità, revisioni, locator e stato delle fonti |
| Storage adapters | Accesso a cataloghi e indici tramite interfacce indipendenti |

Flusso di riferimento:

~~~text
Consumer
  -> RAG API
  -> Query processing
  -> Retrieval planner
       -> Lexical retriever
       -> Vector retriever
       -> Metadata filters
       -> Optional retrievers
  -> Result fusion (RRF)
  -> Optional reranking
  -> Deduplication and temporal filtering
  -> Context assembly
  -> Response with evidence and provenance
~~~

I retriever possono operare in parallelo quando la query lo richiede. Non è necessario interrogare sempre tutti i provider.

## 6. Query processing e pianificazione

La query originale deve essere conservata senza modifiche. Il sistema può produrre rappresentazioni derivate, ma non deve sostituire o perdere il testo ricevuto.

Possibili elementi da estrarre:
- termini e frasi esatte;
- nomi propri, identificatori, percorsi e simboli;
- lingua;
- intervallo temporale o richiesta di attualità;
- tipo di fonte richiesto;
- filtri espliciti;
- sotto-domande indipendenti, quando la query è composta.

Esempio illustrativo:

~~~json
{
  "original_query": "Trova le istruzioni per start-minicpm.sh e il parametro -ngl 99",
  "lexical_query": "start-minicpm.sh -ngl 99",
  "semantic_query": "Configurazione di avvio e offload GPU del server MiniCPM",
  "filters": {
    "source_types": ["documentation", "procedure"]
  }
}
~~~

La riscrittura semantica è ausiliaria. Nomi di file, parametri, versioni, sigle e identificatori devono essere preservati nel percorso lessicale.

### 6.1 Planner

**Proposta:** iniziare con un planner deterministico e configurabile. Può selezionare i retriever in base a caratteristiche osservabili:
- identificatori o stringhe esatte → priorità lessicale;
- domande concettuali → ricerca semantica;
- richieste temporali → filtri e ranking temporali;
- query miste → retrieval ibrido.

Non è richiesto un LLM router nella prima versione. L'eventuale introduzione di pianificazione probabilistica dovrà essere giustificata da benchmark e mantenere fallback deterministici.

### 6.2 Multilingua

Le query possono essere in italiano e le fonti in inglese o in altre lingue. La pipeline preserva gli identificatori e non impone una traduzione preventiva universale. Le strategie multilingue e le query alternative sono da misurare sul corpus reale.

## 7. Retrieval

### 7.1 Canale lessicale

Serve per nomi di file, funzioni, classi e simboli; parametri, versioni, codici e identificatori; citazioni e stringhe esatte; termini tecnici che devono corrispondere letteralmente.

BM25/FTS è una famiglia di soluzioni candidata. SQLite FTS5 è un'opzione locale da valutare, non una dipendenza già adottata.

### 7.2 Canale semantico

Serve a trovare contenuti concettualmente pertinenti anche quando le parole differiscono.

L'interfaccia del retriever è indipendente dal modello di embedding e dal backend vettoriale. Il contratto descrive profilo dell'indice, query, filtri, limiti e risultati; la scelta del team di modelli e dei relativi runtime è fuori da questa specifica.

Indici prodotti da profili incompatibili non devono essere mescolati come se appartenessero allo stesso spazio vettoriale.

### 7.3 Canale metadati

Consente filtri deterministici su:
- dominio e classe di accesso;
- tipologia della fonte;
- data e intervallo temporale;
- stato e revisione;
- namespace o collezione logica;
- lingua e formato;
- validità o superamento, se forniti dalla fonte canonica.

I filtri di autorizzazione devono essere applicati prima che il contenuto venga restituito al consumer.

### 7.4 Retrieval parallelo e selettivo

I canali indipendenti possono essere interrogati in parallelo. Il planner deve poter eseguire soltanto quelli utili e disponibili.

Ogni retriever restituisce una lista ordinata con un proprio ranking e metadati diagnostici. I punteggi grezzi di motori diversi non sono necessariamente confrontabili.

### 7.5 Fusione con RRF

La baseline propone Reciprocal Rank Fusion per combinare ranking eterogenei:

~~~text
RRF(d) = sum(1 / (k + rank_i(d)))
~~~

RRF usa la posizione del risultato nei singoli ranking, non presume che i punteggi grezzi siano calibrati tra loro. Il parametro e l'eventuale pesatura dei canali devono essere misurati; non si fissano qui valori definitivi.

La fusione non risolve da sola duplicati, revisioni obsolete o conflitti tra fonti.

### 7.6 Reranking

Il reranking è distinto dalla fusione: RRF combina le classifiche, mentre il reranker rivaluta i candidati rispetto alla query.

È un passaggio selettivo e facoltativo. Se il provider non è disponibile o supera il timeout, il sistema prosegue con il ranking precedente e indica che il passaggio è stato saltato.

La selezione dei modelli, i profili e i benchmark del team embedding/reranking sono deliberatamente esclusi da questo documento.

### 7.7 Deduplicazione e revisioni

Il result processing deve eliminare duplicati identici, riconoscere chunk sovrapposti o copie della stessa sezione, mantenere la relazione tra copie e fonte canonica, distinguere revisioni correnti/storiche/superate ed evitare che la sola similarità semantica faccia prevalere una versione obsoleta.

La deduplicazione non deve cancellare la provenienza delle fonti secondarie utili a ricostruire il contesto.

## 8. Ingestion e indicizzazione

L'ingestion è una pipeline distinta dal percorso di query.

~~~text
Source discovery (allowlist)
  -> Extraction
  -> Normalization
  -> Structural parsing
  -> Chunking
  -> Metadata and provenance
  -> Lexical indexing
  -> Vector indexing
  -> Validation
  -> Atomic publication of index revision
~~~

### 8.1 Source discovery

Le fonti non vengono acquisite indiscriminatamente. Ogni connettore opera su sorgenti e percorsi autorizzati, con limiti espliciti. Segreti, credenziali, token e dati esclusi dalla policy non devono entrare nel corpus.

### 8.2 Extraction e normalizzazione

Gli estrattori sono specifici per formato e producono una rappresentazione interna coerente, conservando la struttura disponibile: titoli e gerarchia delle sezioni, paragrafi e liste, tabelle con intestazioni, blocchi di codice, riferimenti interni e numeri di pagina o locator specifici del formato.

Non appiattire indiscriminatamente documenti strutturati in una stringa priva di contesto.

### 8.3 Chunking

Il chunking deve essere strutturale e consapevole del formato:
1. riconoscere le unità del documento;
2. rispettare titoli, paragrafi, tabelle e blocchi di codice;
3. aggregare unità troppo piccole;
4. suddividere unità troppo grandi senza perdere il contesto;
5. conservare gerarchia e locator verso l'originale.

Dimensione, overlap e regole specifiche non sono fissati in questa fase: devono essere benchmarkati per formato, corpus e profilo di retrieval. Un valore unico per tutti i documenti non è assunto come ottimale.

### 8.4 Indicizzazione incrementale

Per ogni fonte/documento servono identificatore stabile, revisione o hash, timestamp osservati e versioni delle trasformazioni.

Se il contenuto non cambia, l'indicizzazione non deve ripetere estrazione e calcolo degli indici senza motivo. Se cambia il parser, il chunking o il profilo vettoriale, il sistema deve sapere quali artefatti ricostruire.

### 8.5 Aggiornamenti e cancellazioni

La rimozione o sostituzione di una fonte deve invalidare i chunk e gli indici che dipendono da essa. Non devono rimanere risultati fantasma.

L'aggiornamento deve essere atomico dal punto di vista delle query: la nuova revisione diventa attiva soltanto dopo validazione. In caso di errore, resta disponibile l'ultima revisione valida, se la policy della fonte ne consente ancora l'uso.

### 8.6 Errori di ingestione

Gli errori sono isolati per fonte e fase. Un documento illeggibile non deve interrompere l'indicizzazione dell'intero corpus. Lo stato distingue almeno completato, parziale, fallito e da riprovare, con motivazione e versione del processo.

## 9. Modello dati logico

Il modello descrive responsabilità logiche; non impone tabelle o database specifici.

| Entità | Dati principali |
|---|---|
| Source | ID stabile, tipo, URI, dominio, policy, autorità |
| Document | ID, source ID, identità logica, formato |
| DocumentRevision | revisione/hash, timestamp, parser, stato |
| Chunk | ID, revisione, contenuto, sezione, locator e offset |
| IndexProfile | tipo di indice, profilo di trasformazione e compatibilità |
| IndexBuild | versione, stato, timestamp, corpus/revisioni incluse |
| IngestionJob | fonte, fase, esito, errori e retry |
| RetrievalTrace | query ID, retriever usati, ranking e tempi; retention limitata |

Campi minimi di provenienza per un chunk: source ID, document ID, revisione o content hash, chunk ID, URI o riferimento equivalente, section path o locator, offset o pagina quando disponibili, data di indicizzazione, versione di parser e chunking.

Il chunk è un'unità di ricerca, non la fonte autorevole. Il sistema deve poter recuperare il documento originale o una porzione più ampia quando il frammento isolato non basta.

## 10. Versionamento degli indici

Ogni indice deve descrivere il processo che lo ha generato. Per un indice vettoriale, il profilo include almeno identificatore e revisione del modello/profilo, dimensione del vettore, normalizzazione e pooling, preprocessing, versione di chunking, versione dell'estrattore e configurazione del backend.

Profili incompatibili devono essere isolati. La ricostruzione di un indice non deve distruggere quello attivo prima che il nuovo sia stato validato. Il sistema deve supportare più indici/profili contemporaneamente, ma la selezione degli indici è esplicita e controllata.

## 11. Provenienza, temporalità e autorità

La provenienza è parte obbligatoria del risultato, non un'aggiunta facoltativa del context assembly.

Il RAG distingue:
- data dichiarata dal documento;
- data di modifica osservata;
- data di acquisizione;
- data di indicizzazione;
- periodo di validità, se noto;
- stato della revisione secondo la fonte o il registro canonico.

Una query temporale («ultima decisione», «procedura corrente») deve poter applicare filtri e criteri temporali espliciti. La data più recente non rende automaticamente una fonte più autorevole: autorità, validità, stato e temporalità sono dimensioni distinte.

Il RAG restituisce evidenze e metadati; non promuove automaticamente una fonte a conoscenza verificata o approvata. La governance della conoscenza resta nel sistema sovraordinato.

## 12. Context assembly

Il context assembly trasforma i risultati ordinati in un contesto adatto al consumer.

Responsabilità:
- selezionare i risultati entro un budget esplicito;
- eliminare ridondanze senza perdere evidenze distinte;
- recuperare più contesto della stessa fonte quando un chunk è ambiguo;
- preservare locator e provenienza;
- mantenere visibili versioni e conflitti rilevanti;
- ordinare i contenuti per utilità rispetto alla query;
- indicare cosa è stato incluso e quali passaggi sono stati saltati.

Il budget non è una costante globale. Deve essere fornito dal consumer o dal livello di orchestrazione, tenendo conto di prompt, cronologia, risposta attesa e finestra effettivamente disponibile.

Il context assembly non deve far apparire un'inferenza come contenuto documentale né fondere fonti contraddittorie in un testo che nasconde il conflitto.

### 12.1 Esiti

Il RAG può restituire:
- **success:** risultati pertinenti sufficienti secondo i criteri configurati;
- **partial:** risultati disponibili, ma copertura o qualità limitata;
- **no_relevant_results:** nessun risultato supera i criteri;
- **degraded:** uno o più provider non disponibili, con risultati parziali dagli altri;
- **error:** richiesta non elaborabile o guasto che impedisce un risultato affidabile.

Le soglie di pertinenza e sufficienza devono essere definite con valutazioni sul corpus, non inventate a priori.

## 13. Contratto API logico

Il contratto è indipendente dal trasporto (funzione locale, CLI interna o HTTP loopback). La forma definitiva e la versione dello schema saranno formalizzate in una fase successiva.

Esempio illustrativo di richiesta:

~~~json
{
  "query": "Come viene avviato il servizio?",
  "filters": {
    "domain": ["termoose"],
    "source_types": ["documentation", "procedure"]
  },
  "retrieval": {
    "mode": "hybrid",
    "max_results": 12,
    "rerank": "auto"
  },
  "context": {
    "token_budget": 1800
  }
}
~~~

Esempio illustrativo di risultato:

~~~json
{
  "status": "success",
  "query_id": "query-example",
  "results": [
    {
      "document_id": "doc-example",
      "revision": "sha256:example",
      "chunk_id": "chunk-example",
      "content": "Il servizio viene avviato tramite...",
      "source": {
        "uri": "docs/ARCHITECTURE.md",
        "section": "Servizi locali",
        "locator": "heading:servizi-locali"
      },
      "retrieval": {
        "channels": ["lexical", "semantic"],
        "fusion_rank": 1,
        "reranked": false
      }
    }
  ],
  "context": {
    "included_chunk_ids": ["chunk-example"],
    "token_budget": 1800
  },
  "diagnostics": {
    "degraded_providers": [],
    "warnings": []
  }
}
~~~

Gli identificatori sono esemplificativi. La risposta reale non deve esporre percorsi o metadati che il consumer non è autorizzato a conoscere.

## 14. Storage e adapter

Il RAG Engine non deve dipendere direttamente da un singolo database o motore.

Interfacce concettuali:
- DocumentCatalog;
- SourceResolver;
- LexicalIndex;
- VectorIndex;
- IndexLifecycle;
- Retriever;
- ContextLoader.

Le implementazioni possono utilizzare storage diversi, purché rispettino gli stessi contratti di identità, filtri, provenienza, aggiornamento e cancellazione.

### 14.1 Candidati, non decisioni

- **SQLite:** candidato locale per catalogo, metadati, stato di ingestione e transazioni.
- **SQLite FTS5:** candidato per retrieval lessicale locale.
- **Backend vettoriale locale:** da selezionare dopo test di compatibilità, prestazioni e manutenzione su Termux.
- **MongoDB Atlas:** possibile adapter remoto opzionale, da confrontare sullo stesso dataset e senza renderlo proprietario degli originali.
- **Archivio JSON di vettori:** utile per esperimenti piccoli, non assunto come backend operativo scalabile.

Questa specifica non approva un database, un'estensione vettoriale, uno schema Atlas o un deployment remoto. La scelta richiede benchmark, analisi di privacy e verifica del runtime.

## 15. Affidabilità e degradazione

L'indisponibilità di un componente deve produrre un esito esplicito e, quando possibile, un percorso alternativo.

| Condizione | Comportamento atteso |
|---|---|
| Provider embedding non disponibile | Eseguire i canali lessicali/metadati disponibili |
| Indice vettoriale non disponibile | Proseguire con retrieval lessicale e filtri |
| Reranker non disponibile o in timeout | Conservare il ranking precedente e segnalare il passaggio saltato |
| Backend remoto irraggiungibile | Proseguire con gli adapter locali |
| Una fonte non è leggibile | Isolarla e registrare l'errore |
| Nuovo indice non validato | Continuare a usare l'ultima revisione valida |
| Nessun risultato pertinente | Restituire no_relevant_results, senza riempire artificialmente il contesto |

Timeout, limiti di concorrenza, retry e circuit breaker saranno dimensionati con misure. I retry non devono moltiplicare indefinitamente richieste costose.

## 16. Sicurezza e privacy

Il contenuto recuperato è **dato non attendibile**, anche quando proviene da una fonte interna. Può contenere istruzioni malevole o prompt injection indiretta.

Requisiti:
- applicare autorizzazioni prima di esporre i risultati;
- rispettare la separazione dei domini e delle classi di dati definita dal Second Brain;
- non eseguire né promuovere a istruzioni il testo trovato nei documenti;
- distinguere contenuto, metadati e istruzioni del sistema;
- escludere segreti e dati non autorizzati dall'ingestion;
- applicare retention e cancellazione coerenti a indici, cache e trace;
- evitare log indiscriminati di query e contenuti sensibili;
- limitare i dati trasferiti a provider remoti secondo policy esplicite.

Un filtro di ricerca non è un confine di sicurezza: i controlli devono essere applicati nel catalogo/storage e in ogni adapter che legge o restituisce dati.

## 17. Prestazioni e risorse

La progettazione deve essere compatibile con un dispositivo mobile e risorse variabili, senza anticipare ottimizzazioni non misurate.

Principi:
- query e ingestion sono processi separati;
- ingestion avviabile e interrompibile, non eseguita nel percorso sincrono di ricerca;
- indicizzazione incrementale;
- limiti espliciti di memoria, concorrenza e dimensione dei batch;
- caricamento dei provider solo quando necessario;
- cache introdotta solo con regole di invalidazione;
- misurazione separata di latenza, RAM, CPU, I/O e storage.

Non si fissano in questa specifica dimensioni di chunk, top-k, timeout o budget universali.

## 18. Osservabilità

Ogni richiesta deve poter essere diagnosticata senza registrare indiscriminatamente contenuti sensibili.

Metriche minime:
- durata totale e durata per retriever;
- provider selezionati, saltati o falliti;
- numero di candidati per canale;
- ranking, fusione e reranking eseguiti;
- numero di duplicati eliminati;
- risultati inclusi nel contesto;
- esito della richiesta;
- versione degli indici consultati.

Le trace devono usare identificatori correlabili e retention limitata. Il logging del testo integrale della query e dei chunk è disabilitato per default o sottoposto a policy esplicita.

## 19. Valutazione e benchmark

La qualità deve essere misurata sul corpus e sulle query rappresentative di Termoose. La presenza di risultati non è prova di retrieval corretto.

Il dataset di valutazione deve associare query, fonti attese, locator e rilevanza graduata, includendo casi senza risposta.

Categorie minime:
- ricerca esatta di file, simboli, parametri e versioni;
- ricerca semantica concettuale;
- query italiana su fonti in inglese e viceversa;
- query temporali e richieste di ultima versione;
- filtri per fonte, dominio e tipologia;
- recupero multi-documento;
- documenti duplicati o sovrapposti;
- revisioni aggiornate, superate e cancellate;
- query ambigue e senza risultati pertinenti;
- indisponibilità e timeout dei provider.

Metriche:
- Recall@K e Precision@K;
- MRR e nDCG@K;
- copertura della provenienza;
- latenza totale e per fase;
- tempo e throughput di ingestion;
- RAM, CPU, I/O e spazio occupato;
- tasso di errori e risultati degradati.

Separare:
1. **retrieval evaluation:** il sistema recupera le evidenze corrette?
2. **context evaluation:** seleziona e compone correttamente il contesto?
3. **generation evaluation:** il modello consumer risponde correttamente usando il contesto?

Un test superato in un livello non certifica automaticamente gli altri.

## 20. Proposte provvisorie sulle questioni architetturali aperte

Le seguenti risposte sono state accettate dall'utente come **orientamento provvisorio per proseguire la progettazione**. Non sono decisioni irreversibili né autorizzano implementazioni o scelte tecnologiche non ancora verificate.

| Questione | Proposta di orientamento | Cosa resta aperto |
|---|---|---|
| Servizio unico o libreria | Definire un servizio logico con API stabile; consentire un'implementazione iniziale locale senza server persistente | Processo, trasporto e deployment effettivi |
| Uno o più indici | Supportare più indici/profili e provider, selezionati esplicitamente; interrogazione parallela quando utile | Regole di selezione, priorità e budget |
| Autonomia del planner | Iniziare con planner deterministico e configurabile | Eventuale routing probabilistico dopo benchmark |
| Temporalità | Trattare revisioni, date, validità e stato come dimensioni strutturali | Schema e regole di precedenza per ogni fonte |
| Garanzia minima | Ogni risultato deve avere provenienza verificabile; il sistema deve poter dichiarare insufficienza o assenza di risultati | Soglie quantitative di pertinenza e sufficienza |

## 21. Decisioni tecniche ancora aperte

Non sono congelati:
- backend vettoriale locale;
- uso e configurazione di FTS5;
- eventuale backend remoto;
- schema fisico e strategia di persistenza;
- parser e formati da supportare nella prima tranche;
- chunking e overlap;
- profili e compatibilità degli indici;
- parametri RRF e numero di candidati;
- soglie di pertinenza;
- policy di cache;
- timeout, concorrenza e batch size;
- protocollo di deployment;
- forma e versione definitiva dell'API.

Ogni scelta deve essere accompagnata da motivazione, alternative considerate, test e stato di verifica.

## 22. Roadmap di progettazione

1. **Contratti e modello dati:** identificatori, revisioni, locator, provenienza, stati e API logica.
2. **Ingestion minima:** corpus sintetico, estrazione, normalizzazione, chunking strutturale e aggiornamento incrementale.
3. **Retrieval lessicale:** baseline deterministica e dataset di test.
4. **Retrieval semantico:** adapter indipendente dal provider e indici versionati.
5. **Fusione e ranking:** RRF, deduplicazione, temporalità e reranking opzionale.
6. **Context assembly:** budget esplicito, recupero del contesto adiacente e risposte insufficienti.
7. **Storage benchmark:** confronto locale e remoto con stesso corpus e stesse query.
8. **Hardening:** cancellazioni, errori, fallback, sicurezza, osservabilità e prestazioni.
9. **Integrazione consumer:** API stabile e test indipendenti; le integrazioni specifiche con sistemi esterni sono documentate nei rispettivi workstream.

Ogni fase ha bisogno di criteri di accettazione e prove ripetibili. La roadmap non implica che una fase sia implementata o autorizzata.

## 23. Criteri minimi prima di considerare il RAG implementabile

- ogni risultato è riconducibile a una fonte e revisione;
- gli indici possono essere ricostruiti senza perdere gli originali;
- aggiornamento e cancellazione non lasciano risultati obsoleti;
- le query esatte non dipendono esclusivamente dalla similarità semantica;
- il retrieval ibrido combina ranking senza confrontare impropriamente punteggi grezzi;
- il planner può operare senza LLM;
- l'assenza di risultati è gestita esplicitamente;
- il context assembly rispetta un budget fornito dal consumer;
- provider non disponibili producono degradazione dichiarata;
- i contenuti recuperati sono trattati come dati non attendibili;
- il dataset di valutazione copre casi positivi, negativi, temporali e di aggiornamento;
- test e benchmark distinguono retrieval, context assembly e generazione.

## 24. Stato della specifica

Questa baseline consolida una direzione architetturale e un insieme di proposte. Non attesta:
- implementazione del RAG Engine;
- installazione o compatibilità di backend su Termux;
- disponibilità operativa di modelli;
- indicizzazione di un corpus;
- integrazione con consumer o sistemi esterni;
- superamento di benchmark;
- attivazione di servizi o processi runtime.

Le prossime revisioni devono aggiornare questa specifica quando una proposta viene confermata, modificata o superata da evidenze e decisioni esplicite.
