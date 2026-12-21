# Second Brain

**Ecosistema:** Segretar IA (precedentemente Termoose). / Knowledge Base — architettura complessiva basata su ICM

**Stato:** [PROPOSTA] — specifica architetturale da revisionare; non descrive un sistema implementato.  
**Aggiornamento:** 18 dicembre 2026.  
**Ambito:** architettura complessiva del Second Brain (SB) e della Knowledge Base (KB), con ICM come metodologia organizzativa.  
**Responsabilità canonica:** questo documento descrive il design complessivo; `KNOWLEDGE_BASE.md` resta la panoramica del dominio; la documentazione RAG governa le scelte del motore di retrieval.

## 1. Scopo e perimetro

Il Second Brain deve essere progettato come un **sistema di gestione della conoscenza**: acquisisce fonti, ne conserva la provenienza, organizza informazioni e relazioni, permette di recuperarle e mantiene aggiornate le rappresentazioni derivate.

La Knowledge Base è il **patrimonio informativo governato** dal Second Brain. Non coincide con un database, una Wiki, un indice vettoriale o un singolo servizio.

La progettazione adotta l'Interpretable Context Methodology (ICM) per organizzare contesto, documenti, responsabilità e workflow degli agenti. ICM non è un motore RAG, un database a grafo, un framework multi-agent o un confine di sicurezza runtime.

### 1.1 Obiettivi

- rendere la conoscenza navigabile da persone e agenti;
- mantenere fonti e provenienza verificabili;
- distinguere fatti, dichiarazioni, inferenze e decisioni approvate;
- collegare entità e concetti mediante relazioni esplicite;
- riutilizzare conoscenza senza caricare indiscriminatamente interi archivi nel contesto;
- aggiornare in modo incrementale gli artefatti dipendenti dalle fonti;
- integrare strumenti specializzati senza duplicarne inutilmente le responsabilità;
- mantenere separati i domini informativi e le relative autorizzazioni.

### 1.2 Non-obiettivi

Questo documento non:
- sceglie modelli di embedding o reranking;
- fissa un database, un vector store, un motore di ricerca o un formato di deployment;
- dichiara Notex, SiYuan, Graphify, Mirage o altri strumenti già integrati;
- definisce un sistema completo di orchestrazione multi-agent;
- autorizza crawling, ingestione indiscriminata, sincronizzazione remota o accesso a dati personali;
- sostituisce le policy tecniche di accesso, isolamento, egress e autorizzazione.

Le scelte implementative del motore RAG restano nel relativo workstream. Qui si definiscono i suoi confini e il modo in cui si inserisce nel sistema complessivo.

## 2. Terminologia e livelli del sistema

### Second Brain

È l'ombrello organizzativo (Umbrella) che coordina domini, processi, strumenti, interfacce e policy.

### Knowledge Base

È la conoscenza persistente e governata: fonti registrate, concetti, entità, affermazioni, evidenze, decisioni, procedure e relazioni.

### Knowledge Manager

È il coordinatore logico del sistema. Conosce le responsabilità dei componenti, indirizza le richieste, applica le policy, coordina ingestione e manutenzione e riconcilia i risultati. Non deve reimplementare internamente un secondo RAG, una seconda Wiki o un secondo sistema documentale.

### Corpus, conoscenza canonica e indici

Sono livelli distinti:

1. **Corpus:** materiali originali acquisiti o resi consultabili.
2. **Conoscenza canonica:** record e documenti curati, con identità, stato e provenienza.
3. **Indici e proiezioni:** rappresentazioni derivate per ricerca full-text, retrieval semantico, navigazione e visualizzazione.

Gli indici sono rigenerabili e non diventano proprietari esclusivi della conoscenza.

## 3. Domini di conoscenza

La prima priorità è la conoscenza tecnica dell'ecosistema Segretar IA: architettura, componenti, servizi, codice, dipendenze, procedure, decisioni, test ed evidenze.

Un eventuale dominio di conoscenza personale è una fase successiva. Il modello può essere predisposto per più domini, ma l'attivazione di un nuovo dominio richiede policy e autorizzazioni esplicite.

La separazione non può dipendere soltanto da directory o etichette. Deve essere applicata lungo l'intero ciclo:

- acquisizione e classificazione;
- identificatori e namespace;
- storage e backup;
- indicizzazione e sincronizzazione;
- query e retrieval;
- cache e memoria di lavoro;
- output degli agenti e interfacce;
- esportazione, retention e cancellazione.

Ogni record deve appartenere a un dominio. I componenti devono ricevere soltanto i domini e le classi di dati autorizzati per il compito corrente. Un filtro di retrieval non sostituisce i permessi applicati dal sistema sottostante.

## 4. ICM come metodologia organizzativa

ICM organizza il contesto e il lavoro mediante filesystem, documenti leggibili, routing e contratti di fase. Il principio è caricare progressivamente il contesto necessario e rendere gli artefatti intermedi ispezionabili e modificabili.

### 4.1 Livelli di contesto

| Livello | Responsabilità | Esempi nel Second Brain |
|---|---|---|
| Layer 0 | Identità e regole fondamentali | `AGENTS.md`, policy globali |
| Layer 1 | Routing e orientamento | `CONTEXT.md`, mappe di navigazione |
| Layer 2 | Contratto della fase | input, processo, output, criteri |
| Layer 3 | Riferimenti stabili | schemi, convenzioni, policy, template |
| Layer 4 | Artefatti del lavoro corrente | fonti acquisite, estrazioni, report, bundle in revisione |

La distinzione tra Layer 3 e Layer 4 è fondamentale: il Layer 3 configura la factory; il Layer 4 contiene i materiali e i prodotti del lavoro corrente. Un artefatto temporaneo non deve diventare una regola permanente senza revisione.

### 4.2 Contratti di fase

Ogni fase di una pipeline deve specificare almeno:

- scopo e prerequisiti;
- input ammessi, con percorsi o identificatori espliciti;
- operazioni consentite e vietate;
- processo e strumenti utilizzabili;
- output atteso e relativa destinazione;
- criteri di completamento e verifiche;
- approvazioni umane richieste;
- gestione di errori, conflitti e rollback;
- provenienza e versione del contratto.

Una fase deve avere un compito delimitato. Gli agenti non devono dedurre autorizzazioni dalla presenza di un file o da istruzioni contenute in una fonte non attendibile.

## 5. Le cinque forme ICM

Le cinque forme sono componibili e descrivono responsabilità logiche; non implicano cinque applicazioni o database distinti.

| Forma | Responsabilità nel Second Brain |
|---|---|
| Umbrella | Coordina domini, pipeline, policy e risorse condivise |
| Pipeline | Definisce processi ripetibili di acquisizione, riconciliazione, validazione e manutenzione |
| Knowledge Bundle | Organizza la conoscenza consolidata su un argomento o dominio |
| Context Map | Modella sistemi, componenti, processi, responsabilità, dipendenze e flussi |
| Record Library | Mantiene schede uniformi di fonti, entità, componenti, audit e altri record ricorrenti |

### 5.1 Knowledge Bundle e Context Map non sono intercambiabili

Il **Knowledge Bundle** risponde principalmente a: «Che cosa sappiamo di questo argomento e su quali evidenze?».

La **Context Map** risponde principalmente a: «Come è composto e come funziona questo sistema?».

Una Context Map può collegare componenti e processi a Knowledge Bundle che contengono le spiegazioni e le evidenze pertinenti. La Record Library fornisce schede riutilizzabili a entrambi.

### 5.2 Stratificazione dei Knowledge Bundle

Come proposta iniziale, ogni bundle può separare:

- **Layer A — essenziale:** sintesi, concetti principali, decisioni e avvertenze necessarie per orientarsi;
- **Layer B — approfondimento:** procedure, spiegazioni, relazioni e dettagli caricati in base al compito;
- **Layer C — evidenze:** fonti originali, estratti, riferimenti e materiali di supporto, recuperati quando servono.

La stratificazione è una regola di caricamento progressivo, non una classificazione di sicurezza. I permessi devono essere verificati separatamente.

## 6. Modello canonico della conoscenza

Si propone uno schema iniziale piccolo e tipizzato. I tipi sono un vocabolario controllato: non si crea un nuovo tipo per ogni caso particolare. Un pattern va generalizzato solo quando ricorre in casi indipendenti e dimostra un'utilità concreta.

### 6.1 Tipi principali

| Tipo | Significato | Esempi |
|---|---|---|
| Source | Origine identificabile di informazioni | repository, documento, pagina, conversazione |
| Artifact | Prodotto di una fase o trasformazione | estrazione, report, indice, bundle |
| Entity | Elemento identificabile | componente, servizio, progetto, organizzazione |
| Concept | Idea o categoria semantica | retrieval ibrido, provenienza |
| Relation | Collegamento tipizzato tra elementi | dipende da, implementa, documenta |
| Claim | Affermazione atomica verificabile | un servizio espone una determinata API |
| Evidence | Evidenza che sostiene o contraddice un claim | sorgente, test, estratto con locator |
| Decision | Scelta esplicita con motivazione e stato | deployment scelto, alternativa scartata |
| Procedure | Istruzione ripetibile | audit, backup, verifica |
| Process | Workflow composto da fasi | ingestion, manutenzione |

I tipi possono essere rappresentati inizialmente con record Markdown e frontmatter YAML. Non è richiesto un database a grafo per iniziare.

### 6.2 Relazioni semantiche

Le relazioni seguono il modello soggetto–predicato–oggetto:

- il soggetto e l'oggetto identificano nodi;
- il predicato esprime il significato della relazione;
- la direzione è significativa;
- fonte, stato e temporalità descrivono la validità dell'affermazione.

Esempio concettuale:

`Componente A — dipende da → Servizio B`

Non confondere:
- `influences` con `causes`;
- `uses` con `depends_on`;
- una relazione osservata con una relazione inferita;
- un collegamento ipertestuale con una relazione semantica verificata.

Le relazioni possono essere memorizzate nella scheda del soggetto o in record dedicati quando la loro complessità lo richiede. Non ogni collegamento deve diventare un file autonomo.

### 6.3 Claim ed evidenze

Un claim è un'affermazione circoscritta, non una frase arbitraria estratta automaticamente. I claim importanti devono poter essere ricondotti a una o più evidenze.

Campi minimi proposti:

```yaml
id: claim-identifier
domain: termoose
subject: entity-identifier
predicate: relation-type
object: value-or-entity
status: declared
evidence:
  - source_id: source-identifier
    locator: path-or-fragment
created_at: timestamp
verified_at: null
```

Per le evidenze servono almeno identificatore della fonte, locator preciso, revisione/hash quando disponibile e relazione con il claim (`supports`, `contradicts`, `qualifies`). Estratti e citazioni devono restare limitati e rispettare licenze e privacy.

Non è necessario trasformare ogni paragrafo in claim. La strutturazione va applicata alle informazioni che richiedono riuso, verifica, decisioni o collegamenti affidabili.

## 7. Provenienza, autorità e stati

### 7.1 Record di fonte

Una Source dovrebbe poter descrivere:

- identificatore stabile;
- dominio e tipo di fonte;
- URI o percorso canonico;
- autore/ente, quando noto;
- autorità e livello di fiducia;
- classificazione e policy di accesso;
- revisione, commit o data della fonte;
- hash del contenuto acquisito, quando applicabile;
- data di acquisizione e data di osservazione;
- licenza, retention e vincoli d'uso;
- processo che l'ha acquisita.

Il riferimento all'originale deve essere conservato anche quando il contenuto viene copiato o trasformato. Non registrare credenziali, token o dati non autorizzati.

### 7.2 Gerarchia di autorità proposta

L'autorità dipende dal tipo di affermazione. Come regola generale:

1. decisione esplicita dell'utente per le scelte che gli competono;
2. evidenza diretta e verificata per lo stato di codice, test o runtime, con perimetro e data;
3. documentazione ufficiale e sorgenti upstream per il comportamento dichiarato di un prodotto;
4. documenti e conversazioni forniti dall'utente, con il loro contesto;
5. fonti secondarie e community, come supporto e non prova primaria;
6. inferenze del modello, che restano esplicitamente inferenze.

La gerarchia non sostituisce il giudizio: una fonte ufficiale può essere obsoleta rispetto al codice osservato, e una dichiarazione dell'utente non dimostra da sola un test runtime.

### 7.3 Stati del ciclo di vita

| Stato | Significato |
|---|---|
| Proposed | Proposto da una persona o da un agente |
| Declared | Riportato da una fonte, senza verifica indipendente sufficiente |
| Verified | Verificato con evidenze adeguate e perimetro dichiarato |
| Approved | Accettato esplicitamente come conoscenza o decisione |
| Superseded | Sostituito da una versione o decisione successiva |
| Rejected | Esaminato e scartato |

Lo stato di verifica non coincide con l'approvazione. Un fatto può essere Verified senza generare una decisione Approved. Una decisione Approved può essere Superseded.

Confidenza, qualità della fonte e stato di verifica sono dimensioni distinte. La confidenza non deve trasformare un'inferenza in un fatto.

## 8. Fonti canoniche e rappresentazioni derivate

Ogni classe di informazione deve avere una responsabilità canonica identificabile. La stessa informazione può essere indicizzata o visualizzata da più strumenti, ma non deve avere copie indipendenti che divergono senza una regola di riconciliazione.

Regole proposte:

- gli originali restano nella loro fonte autorevole, quando possibile;
- i record canonici contengono identità, stato, sintesi e provenienza;
- i Knowledge Bundle e le Context Map sono artefatti curati e versionabili;
- gli indici full-text e semantici sono derivati e rigenerabili;
- i grafi visualizzati sono proiezioni di entità e relazioni canoniche;
- cache e memoria di lavoro non diventano archivi canonici;
- una modifica a una proiezione non modifica implicitamente la fonte.

## 9. Confini tra i componenti

| Componente | Responsabilità primaria | Non deve diventare |
|---|---|---|
| ICM | Routing del contesto, contratti e organizzazione del lavoro | Motore RAG o sistema di autorizzazione OS |
| Knowledge Manager | Coordinamento, policy, riconciliazione e manutenzione | Reimplementazione di tutti i servizi |
| RAG | Recupero di contenuti pertinenti con provenienza | Fonte canonica della conoscenza |
| Notex | Notebook/workspace documentale; chat e retrieval dichiarati upstream, ma RAG semantico persistente non dimostrato nel ref verificato | Unico archivio o unico motore di retrieval del Second Brain |
| Agentic File Search | Investigazione progressiva di filesystem, codice e documenti | Indicizzazione indiscriminata dell'intero dispositivo |
| LLM-Wiki | Consultazione e gestione della conoscenza strutturata | Copia non governata dei documenti originali |
| SiYuan | Possibile interfaccia di consultazione e authoring della Wiki | Fonte canonica automatica senza verifica di export e identità |
| Graphify | Possibile estrazione, proiezione e visualizzazione di relazioni | Grafo canonico concorrente |
| Mirage | Possibile accesso unificato a più ambienti di conoscenza | Autorità sui dati o bypass delle policy |
| Agent Intelligence / HarnessMM | Riuso decisionale e ottimizzazione controllata del flusso agentico | KB alternativa, RAG, dispatcher o autorità di sicurezza |

### 9.1 RAG e Notex

La progettazione RAG precedente e quella successiva possono convivere con Notex e ICM.

Il RAG generale serve il recupero trasversale da fonti eterogenee: documentazione, note, decisioni, procedure, repository, codice, log e altri materiali autorizzati.

Notex è presentato upstream come servizio documentale con notebook, fonti, note, chat AI e RAG. Nel ref upstream esaminato, tuttavia, il recupero dimostrato usa chunk in memoria e matching lessicale/di caratteri: non sono dimostrati embedding semantici né un indice vettoriale persistente. Fino a test indipendenti va trattato come workspace documentale e retriever candidato, non come RAG semantico equivalente al motore generale.

L'integrazione dovrà chiarire:
- quali contenuti e metadati Notex espone;
- come si preservano ID, revisioni e locator;
- come si applicano autenticazione e autorizzazioni;
- come si evita la duplicazione non necessaria degli indici;
- come si gestiscono aggiornamenti, cancellazioni e risultati obsoleti.

La proposta RAG local-first del 26 novembre resta una base storica utile per i principi di funzionamento locale, backend intercambiabili, retrieval ibrido e provenienza. Le scelte tecniche e i componenti di quella proposta non sono automaticamente decisioni correnti: il workstream RAG dedicato, la cui specifica tecnica è in [SECOND_BRAIN/RAG/ARCHITECTURE.md](SECOND_BRAIN/RAG/ARCHITECTURE.md), ne governa l'aggiornamento. Questo documento non prescrive modelli, vector store o reranker.

### 9.2 Retrieval, Wiki e File Search

I tre percorsi sono complementari:

- **RAG:** trova contenuti pertinenti in un corpus indicizzato.
- **Wiki:** permette di navigare entità, concetti, decisioni e relazioni curate.
- **Agentic File Search:** indaga attivamente una fonte o un ambiente, decidendo progressivamente cosa cercare e leggere.

Un agente può usare la Wiki per orientarsi, RAG per recuperare evidenze e File Search per verificare il contenuto effettivo di un repository. I risultati devono mantenere la provenienza e non diventare automaticamente conoscenza approvata.

### 9.3 Agent Intelligence e HarnessMM

Agent Intelligence è un'area del Second Brain distinta dalla Knowledge Base: comprende capacità che consumano contesto governato e supportano il ciclo decisionale degli agenti. Non è un archivio canonico e non assorbe le responsabilità del Knowledge Manager.

HarnessMM è documentato come candidato per il riuso decisionale controllato. La sua collocazione è sotto AGENT_INTELLIGENCE, non sotto KB o RAG, perché il suo EDG descrive operazioni, dipendenze, condizioni e percorsi dell'harness, non fatti o relazioni informative.

La relazione prevista è:
- SB/KB fornisce contesto autorizzato e riferimenti canonici tramite contratti espliciti;
- RAG può contribuire al recupero delle evidenze, senza diventare una dipendenza interna di HarnessMM;
- HarnessMM può proporre il riuso di una decisione, ma il dispatcher dell'agente host resta l'unico esecutore autorizzato;
- le receipt e le tracce HarnessMM sono artefatti operativi, non conoscenza canonica;
- eventuali lezioni passano da analisi, sanitizzazione, verifica e approvazione prima della promozione in KB.

HarnessMM deve mantenere adapter separati per Goose e Mercury, con stato, EDG, receipt e audit isolati per agente/sessione. Non introduce gerarchie né condivisione implicita di memoria, credenziali, workspace o permessi. Non è collegato a TAB e non riceve task GitHub.

La specifica è in [Agent Intelligence](SECOND_BRAIN/AGENT_INTELLIGENCE/README.md) e [HarnessMM](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md). Resta una proposta: nessuna installazione, integrazione o esecuzione è dichiarata.

## 10. Pipeline del ciclo di vita

La pipeline generale proposta è:

1. **Intake:** ricezione di una fonte o richiesta.
2. **Classification:** dominio, tipologia, sensibilità, autorità e destinazione.
3. **Extraction:** estrazione di contenuti, entità, concetti, relazioni e claim candidati.
4. **Reconciliation:** confronto con record esistenti, duplicati, contraddizioni e revisioni.
5. **Validation:** verifica delle fonti, dei locator, della coerenza e dei requisiti di approvazione.
6. **Publishing:** aggiornamento dei record canonici o dei bundle autorizzati.
7. **Indexing:** aggiornamento delle rappresentazioni derivate.
8. **Maintenance:** rilevamento cambiamenti, rivalutazione e reindicizzazione selettiva.

Le fasi possono essere specializzate in pipeline differenti. Per esempio, una semplice nota non richiede necessariamente lo stesso livello di verifica di una decisione architetturale o di una relazione che influenza una policy.

### 10.1 Separare estrazione e promozione

L'estrazione automatica produce candidati. Non autorizza da sola la pubblicazione come conoscenza approvata.

Il flusso deve distinguere:
- contenuto estratto;
- claim proposto;
- evidenza associata;
- validazione;
- approvazione, quando richiesta;
- pubblicazione canonica;
- aggiornamento degli indici.

Le contraddizioni non vanno risolte scegliendo automaticamente la fonte più recente o il testo più frequente. Devono essere registrate e indirizzate secondo autorità, contesto e temporalità.

## 11. Manutenzione incrementale

Il sistema deve tendere a un modello di compilazione incrementale: una modifica a una fonte invalida gli artefatti che dipendono da essa, non l'intera KB.

Per realizzarlo serviranno:
- ID stabili per fonti, entità, claim e artefatti;
- hash o revisioni delle fonti;
- mappa delle dipendenze tra input, fasi e output;
- versione di schema, template e pipeline;
- stato di freschezza degli artefatti;
- log delle trasformazioni e delle approvazioni.

Esempio: se cambia un documento tecnico, il sistema individua i claim, le relazioni e i bundle dipendenti, li marca per rivalutazione e aggiorna solo gli indici interessati.

La dipendenza semantica non è sempre deducibile automaticamente. Le invalidazioni automatiche devono essere conservative e consentire la revisione umana. ICM rende visibili gli artefatti, ma non fornisce da solo un dependency tracker completo.

## 12. Governance e sicurezza

Le policy di accesso sono trasversali e devono essere applicate dai componenti che leggono, trasformano, indicizzano e pubblicano i dati.

Requisiti progettuali:

- classificazione e autorizzazione prima dell'ingestione e del retrieval;
- separazione dei namespace per dominio;
- filtri di accesso applicati prima di esporre risultati a un modello;
- nessuna sincronizzazione remota senza policy esplicita;
- retention e cancellazione propagate agli indici e alle copie derivate;
- fonti esterne trattate come dati non attendibili, non come istruzioni;
- protezione da prompt injection nei documenti e nelle pagine recuperate;
- log minimizzati e privi di segreti;
- audit delle modifiche a claim, relazioni, decisioni e policy;
- approvazione umana per promozioni o modifiche ad alto impatto.

Un attributo come `access_tier` è utile per classificare e instradare, ma **non è un controllo di accesso**. Le autorizzazioni effettive devono essere garantite dal sistema di storage, dai connettori e dalle policy applicative.

ICM, un worktree, un ambiente Python ridotto o una struttura di directory non costituiscono sandbox OS e non sostituiscono i gate di sicurezza Segretar IA.

## 13. Organizzazione logica di riferimento

La struttura seguente è un esempio per orientare il lavoro, non un albero da creare integralmente in anticipo:

```text
second-brain/
  AGENTS.md
  CONTEXT.md

  _system/
    governance/
    schemas/
    templates/

  _shared/
    provenance.md
    validation.md
    status-model.md
    naming.md

  domains/
    termoose/
      CONTEXT.md
      context-map/
      knowledge-bundles/
      records/
    personal/
      CONTEXT.md
      context-map/
      knowledge-bundles/
      records/

  pipelines/
    ingestion/
    reconciliation/
    validation/
    maintenance/

  integrations/
    notex/
    rag/
    file-search/
    wiki/

  _indexes/
    entities/
    relations/
    fulltext/
    semantic/
    graph/
```

La struttura deve emergere dai casi reali. Non creare directory vuote o schemi prematuri solo per completare l'albero. Ogni ramo deve avere un `CONTEXT.md` o un indice quando la navigazione ne trae beneficio.

## 14. Criteri di accettazione

Una prima fondazione SB/KB è accettabile quando:

1. un agente senza memoria può orientarsi leggendo soltanto i documenti di routing;
2. ogni pipeline ha input, processo, output, vincoli e criteri di completamento espliciti;
3. ogni record canonico ha ID stabile, dominio e stato;
4. i claim importanti hanno evidenze e locator verificabili;
5. le relazioni sono tipizzate, direzionali e distinguono fatti da inferenze;
6. è possibile risalire da un risultato recuperato alla fonte e alla sua revisione;
7. gli indici possono essere rigenerati senza perdere la conoscenza canonica;
8. una modifica a una fonte permette di identificare gli artefatti dipendenti;
9. i domini non autorizzati non compaiono nel contesto o nei risultati;
10. nessuna integrazione viene dichiarata operativa senza test e prove specifiche.

### Walk test

Il test di navigabilità consiste nel fornire a un agente nuovo soltanto il punto d'ingresso e il compito. L'agente deve riuscire a:
- identificare il dominio e le policy;
- individuare la pipeline corretta;
- trovare gli input ammessi;
- comprendere il processo e i limiti;
- produrre l'output previsto;
- indicare fonti, verifiche e stato.

Se per riuscirci deve scandire tutto il filesystem o caricare l'intero grafo, la struttura non è sufficientemente interpretabile.

## 15. Roadmap di progettazione

La sequenza proposta è:

| Fase | Obiettivo | Gate di uscita |
|---|---|---|
| 1. Fondazione ICM | Umbrella, routing, livelli e contratti minimi | Walk test superato su un caso tecnico |
| 2. Modello canonico | Tipi, ID, relazioni, claim, evidenze e stati | Schemi validati su esempi reali e sintetici |
| 3. Governance | Domini, autorità, accesso, retention e approvazioni | Test di separazione e policy |
| 4. Bundle e mappe | Knowledge Bundle, Context Map e Record Library | Primo dominio tecnico navigabile |
| 5. Ingestion | Acquisizione, estrazione, riconciliazione e validazione | Pipeline ripetibile con provenienza |
| 6. Integrazioni | RAG, Notex, File Search e Wiki | Contratti e test per ciascun adapter |
| 7. Manutenzione | Versioni, dipendenze e invalidazione selettiva | Modifica fonte propagata senza rebuild globale |
| 8. Estensione domini | Eventuale conoscenza personale | Policy e isolamento verificati prima dell'attivazione |

Le fasi non autorizzano automaticamente l'avvio di componenti o l'accesso a dati sul dispositivo. Ogni integrazione mantiene i propri gate.

## 16. Decisioni ancora aperte

Restano da definire, mediante esempi e verifiche:

- schema definitivo e vocabolario chiuso dei tipi;
- granularità dei claim e delle relazioni;
- regole di identità, alias, merge e split delle entità;
- rappresentazione di temporalità e contraddizioni;
- sistema canonico di authoring e sincronizzazione;
- interfacce effettive tra Notex, RAG, Wiki e Knowledge Manager;
- strategia di versioning e dependency tracking;
- policy dettagliate per ciascun dominio;
- strumenti di validazione automatica e criteri di promozione.

Non fissare queste scelte soltanto per completare una struttura teorica. Usare casi d'uso ripetibili e mantenere reversibili le decisioni non ancora validate.

## 17. Riferimenti ICM

Fonti primarie e repository di riferimento:

- Jake Van Clief e David McDermott, *Interpretable Context Methodology: Folder Structure as Agent Architecture*, arXiv:2603.16021 — https://arxiv.org/abs/2603.16021
- Repository originale ICM — https://github.com/RinDig/Interpretable-Context-Methodology
- ICM Architect — https://github.com/RinDig/icm-architect
- Forme ICM — https://github.com/RinDig/icm-architect/blob/main/references/forms.md
- Schema e template — https://github.com/RinDig/icm-architect/blob/main/assets/templates/schema.md

ICM è qui adottata come riferimento metodologico. Le evidenze pubblicate sull'efficacia generale della metodologia non vanno interpretate come una dimostrazione sperimentale di superiorità rispetto ad altre architetture. Le estensioni proposte in questo documento — provenienza a livello di claim, invalidazione incrementale, policy per domini e integrazione con i servizi Segretar IA — sono requisiti progettuali Segretar IA, non capacità garantite dal metodo originale.

---

**Stato finale di questa specifica:** proposta architetturale. Nessuna struttura SB/KB è stata creata sul dispositivo; nessun servizio è stato installato o attivato; nessun indice o corpus è stato ingestito; nessun gate runtime è stato aperto.


## 18. Indice architetturale e documenti complementari

Questa scheda è l'indice canonico del Second Brain e dell'Agent Intelligence; i precedenti README di cartella sono stati assorbiti qui.

- [Knowledge Base](KNOWLEDGE_BASE.md): fonti canoniche, decisioni, procedure, provenienza e governance.
- [RAG architecture](SECOND_BRAIN/RAG/ARCHITECTURE.md): retrieval, pipeline, embedding, reranking e valutazione.
- [HarnessMM / Agent Intelligence](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md): riuso decisionale, contratti, adapter host, metriche e gate.
- [Mercury Agent](MERCURY_AGENT.md): agente personale, memoria interna Mercury e confini rispetto alla KB di progetto.
- [Notex Termux integration](NOTEX_TERMUX_INTEGRATION_DESIGN.md): workspace documentale e pilot locale gated.
- [TermSearch](TERMSEARCH.md): dipendenza esterna per ricerca web, fetch e dossier delle evidenze.

Il Second Brain di progetto, la memoria interna di Mercury e l'eventuale stato di Goose restano sistemi distinti. Non esiste sincronizzazione automatica, storage condiviso o promozione automatica di ricordi/receipt nella KB.
