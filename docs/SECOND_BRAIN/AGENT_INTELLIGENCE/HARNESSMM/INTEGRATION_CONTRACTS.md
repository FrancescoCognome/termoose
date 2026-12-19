# HarnessMM — contratti di integrazione Termoose

**Stato:** [PROPOSTA] — contratti concettuali; nessuno schema è ancora implementato o validato da producer e consumer indipendenti.  
**Ambito:** interfacce stabili tra HarnessMM, Second Brain e host agentici.

## 1. Principio

I contratti appartengono a Termoose e non devono esporre come API pubblica le strutture interne del Persistent Bank, del controller o dei moduli upstream HarnessMM. Questo consente di aggiornare o sostituire HarnessMM senza riprogettare SB/KB, Goose o Mercury.

Ogni contratto deve essere versionato, tipizzato, validato in modo stretto e privo di istruzioni eseguibili arbitrarie.

## 2. Context Provider

Fornisce il contesto minimo autorizzato per il task corrente.

Input concettuali:
- agent_id, session_id, task_id;
- scopo e categoria del task;
- domini/classi di dati richiesti;
- budget e limiti di contesto.

Output:
- riferimenti ai bundle/mappe pertinenti;
- estratti autorizzati e limitati, se necessari;
- provenienza, revisione e locator;
- policy/classificazione applicabili;
- stato di freschezza e limiti noti.

Il provider non restituisce interi archivi per default e non attribuisce permessi operativi. Un riferimento non risolvibile o non autorizzato deve essere negato, non degradato a accesso generico.

## 3. Knowledge Reference

Riferisce un elemento canonico della KB senza copiarne o assumerne la proprietà.

Campi concettuali minimi:
- knowledge_id;
- domain;
- record_type;
- revision o content_hash;
- status (proposed/declared/verified/approved/superseded/rejected);
- source_refs e locator;
- classificazione e policy di accesso.

La risoluzione del riferimento deve verificare identità, revisione, stato e autorizzazione correnti. Una Knowledge Reference non è una prova runtime e non autorizza una callback.

## 4. Execution Context

Descrive il perimetro immutabile del lavoro agentico durante il quale il riuso può essere considerato.

Campi concettuali minimi:
- contract_version;
- agent_id, agent_version;
- session_id, task_id, execution_id;
- tool_catalog_version;
- policy_version e capability snapshot;
- riferimenti ai contesti/Knowledge Bundle utilizzati;
- vincoli di approvazione, timeout e budget;
- identificatore della configurazione HarnessMM/EDG.

Il contesto deve essere ricostruibile e confrontabile. Se cambiano agente, tool catalog, policy, task o sessione, il riuso deve essere rivalutato e normalmente invalidato.

## 5. Tool Catalog e dispatcher host

L'host espone un catalogo di tool con identificatori stabili, schema versionato, capability richieste e condizioni di utilizzo.

HarnessMM può proporre una callback identificata da un tool ID e argomenti tipizzati. Non può:
- inviare shell, argv o script arbitrari;
- scegliere un percorso filesystem non autorizzato;
- invocare direttamente processi o API privilegiate;
- modificare il catalogo o le policy;
- convertire una decisione memorizzata in una nuova capability.

Il dispatcher host rilegge e valida sempre catalogo, schema, argomenti, autorizzazioni e approvazioni prima dell'esecuzione. Il dispatcher resta l'unico componente autorizzato a produrre effetti esterni.

## 6. Execution Receipt

È la prova strutturata dell'esecuzione effettiva, non della sola intenzione.

Campi concettuali:
- receipt_id, contract_version;
- agent_id, session_id, task_id, execution_id;
- tool_id, tool_schema_version;
- hash canonico degli argomenti effettivamente inviati;
- decision ID e model request ID, quando applicabili;
- timestamp di inizio/fine;
- esito tipizzato (success, failure, denied, timeout, unknown);
- exit code o risultato strutturato, se disponibile;
- riferimenti a output/artefatti sanitizzati;
- versione della policy e decisione del dispatcher;
- indicatori di completezza e provenienza.

La receipt deve distinguere fallimento certo da esito incerto. Un timeout dopo un effetto esterno non può essere trattato come prova che l'operazione non sia avvenuta.

Per CCS, il certificato lega il model request bypassato, la decisione riutilizzata e la receipt prodotta. Il certificato non sostituisce la receipt e non può dichiarare successo senza una receipt verificata.

## 7. Invarianti

1. Nessuna callback senza dispatcher host.
2. Nessun riuso se il contesto o lo schema è cambiato.
3. Nessuna promozione automatica di EDG o receipt nella KB.
4. Nessuna credenziale nei contratti, nei grafi o nei report.
5. Nessuna condivisione tra Goose e Mercury salvo riferimenti espliciti, autorizzati e verificati.
6. Ogni fallback deve preservare il normale percorso dell'agente.
7. Le receipt devono essere append-only o comunque versionate in modo da preservare la storia degli esiti.
8. La versione del contratto Termoose è indipendente dalla versione upstream HarnessMM.

## 8. Relazione con SB/KB e promozione delle lezioni

Il Context Provider può usare RAG, Wiki e Knowledge Manager, ma non deve dipendere da un backend specifico. Knowledge Reference punta ai record canonici; non contiene una copia alternativa.

Flusso di promozione proposto:

EDG + receipt → analisi → lezione candidata → sanitizzazione → verifica indipendente → approvazione → procedura/decision/claim in KB

Le tracce operative grezze restano artefatti di audit con retention e accesso definiti. Una ripetizione osservata non diventa automaticamente una regola generale.
