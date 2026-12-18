# Architettura logica

## Vista d'insieme

L'ecosistema comprende interazione/orchestrazione, livello decisionale, servizi trasversali, runtime modelli, strumenti esecutivi e knowledge base. TermSearch è una dipendenza esterna dedicata alla ricerca web, con un confine applicativo distinto dal router operativo Goose. Notex è una seconda dipendenza indipendente per notebook documentali e interrogazione delle fonti.

```text
Utente / interfaccia
       |
Conversation Manager -- sessione principale / fork / stato
       |
d1 Decision Engine ----- routing / budget / strategia / escalation
       |                 Prompt Manager / Language Manager
       |                 Council Manager / Privacy Policy
       |
Model & Tool Runtime
   |          |             |
modelli    specialisti    Goose / shell / API / agenda
       |
Verifiche deterministiche + osservabilità
       |
Knowledge Base / log / decisioni / procedure

Termoose
  +-- Goose execution/router
  +-- agenda, device adapters, memory and knowledge
  +-- external dependencies (independent repositories/services)\n        +-- TermSearch (web search and evidence dossiers)\n        +-- Notex (document notebooks and source-grounded Q&A)\n\n  +-- TermSearch subproject
        +-- hybrid search providers
        +-- evidence normalization/deduplication
        +-- d1-omni-600M Decision Engine (d1-3B fallback)
        +-- AILO-152M-v2-ITA Italian query preparation / Quick
        +-- Obsessive-1.7B English factual research
        +-- Qwen3.5-0.8B evidence extraction / comparison / synthesis
```

Questo schema è architettura target, non descrizione di componenti già tutti implementati.

## Ruoli

- **Interfaccia utente:** acquisisce richieste e presenta risultati. Kai è una possibile interfaccia separata, non implementata nel runtime Termoose descritto.
- **Goose:** agente operativo in Termux, con accesso agli strumenti configurati.
- **Router Goose:** endpoint compatibile OpenAI che instrada richieste agentiche e gestisce backend locali/remoti.
- **TermSearch:** dipendenza esterna indipendente (repository DioNanos/termsearch) per ricerca web ibrida, aggregazione e provenienza delle evidenze. Non esegue i task shell di Goose.\n- **Notex:** dipendenza esterna indipendente (repository smallnest/notex) per notebook documentali e interrogazione delle fonti. Deployment previsto come servizio locale Termux; provider e modelli sono governati da Termoose.
- **d1:** modello decisionale per classificazioni e scelte strutturate; non generatore conversazionale generalista.
- **Modelli specialistici:** coding, ragionamento, agenda, traduzione, embedding, ricerca, matematica e visione.
- **Script/API:** esecuzione ripetibile e verificabile.
- **Knowledge Base:** memoria tecnica del sistema e, successivamente, memoria personale.

## Flusso di una richiesta agentica

1. Acquisizione della richiesta e del contesto pertinente.
2. Controlli deterministici: permessi, policy, stato servizi, risorse e rischi.
3. d1 valuta intento e opzioni strutturate, solo per capacità validate.
4. Router seleziona modello, preset, lingua, strumenti e budget.
5. Se utile, Conversation Manager crea fork e Council Manager coordina partecipanti.
6. Modello o Goose produce piano/azione.
7. I tool eseguono; controlli deterministici verificano gli esiti.
8. Se necessario, d1 sceglie retry, cambio strategia, escalation o stop.
9. Risposta consolidata.
10. Log, metriche e soluzioni riutilizzabili aggiornano la knowledge base.

## Flusso TermSearch

1. Riceve una query di ricerca.
2. d1-omni-600M decide strategia ed effort; d1-3B è il fallback.
3. AILO-152M-v2-ITA prepara query italiane e supporta Quick.
4. I provider web recuperano risultati; Obsessive-1.7B è il ruolo pianificato per ricerca fattuale in inglese.
5. L'aggregatore normalizza e deduplica mantenendo la provenienza.
6. Il sistema costruisce un dossier di evidenze.
7. Qwen3.5-0.8B estrae, confronta e sintetizza le evidenze in italiano.
8. Ogni affermazione deve mantenere riferimenti alle fonti.

TermSearch usa Quick, Balanced e Deep con escalation decisa da d1. I dettagli, i limiti e i componenti ancora non implementati sono in docs/WEB_SEARCH.md.

## Notex: notebook documentali e RAG

Notex è una dipendenza esterna indipendente (repository smallnest/notex), selezionata come alternativa locale a NotebookLM. È prevista come servizio nativo Termux, separato dai processi Termoose. Termoose conserva il controllo della selezione dei modelli, dei provider, delle credenziali e delle policy: Notex deve consumare il router/provider Termoose, non configurare autonomamente account o API key.

Il confine d'integrazione è un adapter in `integrations/notex/` che parla con l'API HTTP locale di Notex. Gli agenti e gli eventuali MCP usano l'adapter, non accedono direttamente ai database o ai file interni di Notex. Le fonti devono mantenere identificatori e provenienza; le risposte devono restituire i riferimenti alle fonti disponibili.

**Stato di maturità:** adozione architetturale approvata, deployment non eseguito. L'ispezione del codice upstream ha rilevato che l'attuale `backend/vector.go` conserva chunk in memoria e usa matching lessicale/carattere; non è ancora dimostrato un RAG semantico persistente. Il pilot non deve essere descritto come sostituto pienamente equivalente a NotebookLM finché retrieval, persistenza e citazioni non superano test dedicati.

## Confini

- d1 sceglie tra opzioni consentite; non concede permessi.
- Prompt Manager costruisce istruzioni; non decide policy di sicurezza.
- Language Manager seleziona lingua; non altera identificatori o dati strutturati.
- Council Manager coordina; la maggioranza non è prova di correttezza.
- Conversation Manager non propaga tutto il contesto indiscriminatamente.
- Goose esegue solo strumenti disponibili e autorizzati.
- TermSearch tratta le pagine web come input non attendibili e non esegue istruzioni contenute nei risultati.
- Verifiche basate su exit code, file riletti, test, schema JSON e altre evidenze osservabili.

## Evoluzione incrementale

Introdurre componenti con interfacce semplici e testabili. Stabilizzare prima router, sicurezza, osservabilità e procedure di base; evitare un framework multi-agente complesso prematuro.


## Struttura software e deployment

La struttura fisica del repository segue un **monorepo modulare**, non una decomposizione preventiva in microservizi. Le applicazioni proprietarie vivono in `apps/`; i contratti interoperabili in `packages/contracts/`; eventuali librerie riusabili restano separate per runtime in `packages/python/` e `packages/node/`; gli adapter verso Goose, TermSearch e Android vivono in `integrations/`; le procedure Termux in `deploy/termux/`.

TermSearch e Goose restano progetti esterni: Termoose conserva solo codice proprietario, adapter, configurazioni non segrete e contratti necessari. I runtime Python e Node.js mantengono toolchain separate. Le interfacce tra linguaggi sono espresse tramite JSON Schema e protocolli documentati.

Questa è una struttura target adottata, non la dichiarazione che i componenti siano già migrati. Il router e l'agenda ricostruiti restano archiviati finché non saranno confrontati con le sorgenti live e coperti da test. La migrazione procede un componente alla volta. Dettagli e convenzioni: [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md).
