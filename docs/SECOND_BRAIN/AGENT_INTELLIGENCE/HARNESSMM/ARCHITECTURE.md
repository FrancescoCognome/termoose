# HarnessMM — architettura e confini in Termoose

**Stato:** [PROPOSTA] — valutazione architetturale; non è un'integrazione implementata o verificata.  
**Aggiornamento:** 19 dicembre 2026.  
**Ambito:** possibile adozione di HarnessMinusMinus (HarnessMM) per Goose e Mercury.  
**Documento sovraordinato:** [Second Brain / Knowledge Base](../../../SECOND_BRAIN_ARCHITECTURE.md).

## 1. Scopo

HarnessMM è un sistema per ottimizzare il flusso decisionale di un agent harness, riducendo chiamate di ragionamento e token di esecuzione quando un'azione già pianificata può essere riutilizzata in condizioni ancora valide, senza sacrificare il successo del task.

Non è:
- un modello linguistico o un sistema che modifica i pesi del modello;
- una memoria conversazionale o una Knowledge Base;
- un motore RAG o un Knowledge Graph;
- un dispatcher di tool autonomo;
- un sostituto delle policy, delle autorizzazioni o dei controlli dell'agente host.

La responsabilità di HarnessMM è limitata alla rappresentazione e al riuso controllato di decisioni e transizioni del flusso agentico.

## 2. Modello concettuale upstream

Il progetto rappresenta il comportamento dell'harness tramite un **Executable Decision Graph (EDG)**.

- I nodi rappresentano operazioni: costruzione del prompt, ragionamento del modello, chiamata a un tool, controllo di una condizione o compattazione del contesto.
- Gli archi di controllo indicano quale operazione può seguire.
- Gli archi di prerequisito indicano quali risultati/receipt devono essere disponibili prima di procedere.
- Il grafo è un modello operativo del processo, non una rappresentazione semantica delle entità e dei fatti del dominio.

Le tre capacità distintive sono:

### 2.1 Guarded Decision Reuse (GDR)

GDR rende disponibile un percorso di riuso per un'azione pianificata in precedenza. Prima di seguirlo, il sistema controlla che i prerequisiti siano soddisfatti e che lo stato corrente sia compatibile con quello per cui la decisione era stata prodotta.

Se manca una receipt, un prerequisito non è soddisfatto, lo stato è cambiato o la corrispondenza è incerta, il percorso riutilizzato non viene seguito: il controllo torna al normale ragionamento del modello.

### 2.2 Certified Callback Substitution (CCS)

CCS sostituisce una chiamata di ragionamento eleggibile con una callback nativa che esegue l'azione già pianificata, usando gli argomenti originali. La certificazione deve collegare almeno:
- l'identificatore della richiesta del modello che è stata saltata;
- la decisione/azione riutilizzata;
- il tool e la versione del suo schema;
- gli argomenti esatti o il loro hash canonico;
- la receipt prodotta dall'esecuzione effettiva;
- l'esito delle guardie e dei prerequisiti.

CCS non deve inventare una nuova azione né tradurre una decisione in una stringa shell. La callback deve passare dal dispatcher trusted dell'agente host.

### 2.3 Recursive Self-Improvement (RSI)

RSI modifica la struttura dell'harness e il grafo di decisione sulla base dei risultati dei task e dei costi misurati. Non modifica i pesi del modello.

In Termoose RSI resta escluso dalla prima integrazione. Un'eventuale fase successiva dovrà separare rigorosamente authoring/training, validation e test, impedire che i dati di test guidino le modifiche e richiedere review e promozione esplicita delle configurazioni.

### 2.4 Provenienza upstream e repository distinti

La verifica live del 19 dicembre 2026 ha individuato due repository pubblici collegati al progetto:

- **Repository dell'autore:** [YuhuaJiang2002/HarnessMM](https://github.com/YuhuaJiang2002/HarnessMM), main osservato a `e6d4f524c9ee7798d450cdf931c82b313cdee522`. Il README di questo repository dichiara che il progetto è anche ospitato da Microsoft.
- **Implementazione ufficiale ospitata da Microsoft:** [microsoft/HarnessMinusMinus](https://github.com/microsoft/HarnessMinusMinus), main osservato a `03724aae4c43e4452563794a904081797e5336fb`. Il README Microsoft la definisce implementazione ufficiale e il repository include `SOURCE_MANIFEST.json`, che descrive un'estrazione dal workspace di ricerca PhiAgent.

Entrambi dichiarano Apache-2.0, Python `>=3.10,<3.15`, package Python `harnessmm` versione `0.2.0`, package Node `harnessmm` versione `0.1.0` e Node.js `>=22`; entrambi dichiarano `private=true` nel `package.json`. Le strutture non sono identiche: il repository Microsoft include il namespace `chisel` e il percorso `legacy/chisel`, mentre il repository dell'autore contiene dati di packaging differenti, tra cui gli asset dell'integrazione Skydive. Anche le dipendenze opzionali di sviluppo differiscono.

**Fonte canonica selezionata per la valutazione e la futura integrazione:** [YuhuaJiang2002/HarnessMM](https://github.com/YuhuaJiang2002/HarnessMM). La scelta segue l'indicazione dell'utente di usare il repository mantenuto dall'autore, che alla verifica del 19 dicembre 2026 risultava il più aggiornato tra i due. Il pin osservato è `e6d4f524c9ee7798d450cdf931c82b313cdee522`; va ricontrollato prima di ogni checkout o integrazione. [microsoft/HarnessMinusMinus](https://github.com/microsoft/HarnessMinusMinus), pin osservato `03724aae4c43e4452563794a904081797e5336fb`, resta una fonte distinta per confronto e provenienza, non la sorgente canonica corrente.

La selezione della fonte non equivale ad approvazione del runtime, né dimostra compatibilità o packaging corretto su Termux. Prima dell'adozione effettiva occorre verificare il pin live, la struttura Python/JavaScript, le dipendenze native e la licenza dei componenti effettivamente riutilizzati. Nessun checkout, installazione o test runtime è stato eseguito.

## 3. Distinzione da SB, KB, RAG e Knowledge Graph

| Elemento | Che cosa rappresenta | Fonte di autorità |
|---|---|---|
| KB / Knowledge Graph | Entità, concetti, claim, evidenze e relazioni informative | Record canonici e fonti con provenienza |
| RAG | Recupero di contenuti pertinenti e delle relative evidenze | Fonti autorizzate e indici derivati |
| ICM / Context Map | Organizzazione del contesto, dei sistemi e delle responsabilità | Contratti e documenti governati |
| EDG HarnessMM | Operazioni, dipendenze, condizioni e percorsi decisionali dell'harness | Versione del grafo, stato runtime e receipt |

Un EDG non è un Knowledge Graph. Un nodo EDG può riferirsi a una procedura o a una decisione della KB, ma non ne diventa il proprietario.

SB/KB può fornire contesto e riferimenti a HarnessMM. HarnessMM può produrre tracce e receipt utili a una successiva analisi. Nessuna traccia EDG viene promossa automaticamente nella KB.

## 4. Collocazione architetturale

HarnessMM appartiene a **SECOND_BRAIN/AGENT_INTELLIGENCE/**: è una capacità agentica che consuma contesto governato, non un sottosistema della KB.

Il modello di integrazione prevede:
- un core HarnessMM e una versione upstream identificata;
- un contratto Termoose indipendente dai dettagli interni di HarnessMM;
- un adapter distinto per Goose e uno per Mercury;
- stato EDG, receipt, configurazioni e audit separati per agente e sessione;
- dispatcher e policy originali di ciascun agente mantenuti come unica autorità esecutiva.

Non è prevista una gerarchia Goose → Mercury o Mercury → Goose. Non è prevista condivisione implicita di memoria, credenziali, workspace, strumenti o autorizzazioni.

## 5. Flusso logico proposto

1. L'agente riceve richiesta, contesto e policy.
2. L'host costruisce un Execution Context identificato e limitato alla sessione/task corrente.
3. Il Context Provider recupera soltanto il contesto autorizzato; eventuali riferimenti KB sono risolvibili tramite interfacce esplicite.
4. HarnessMM valuta se esiste un percorso EDG riutilizzabile.
5. GDR controlla prerequisiti, receipt e stato corrente.
6. Se una CCS è eleggibile, l'adapter richiede al dispatcher host l'esecuzione del tool già autorizzato con argomenti esatti.
7. Il dispatcher applica nuovamente schema, capability, policy e approvazioni; restituisce una Execution Receipt.
8. HarnessMM registra la certificazione e restituisce il controllo all'host.
9. In caso di mismatch, incertezza, errore o assenza di una callback eleggibile, l'host torna al modello senza indebolire le proprie regole.

HarnessMM non deve mai essere il punto in cui vengono concessi permessi. Una decisione precedente non equivale a un'autorizzazione attuale.

## 6. Regole di riuso fail-closed

Il riuso è ammesso soltanto se tutti i controlli richiesti hanno esito positivo:

- agente, sessione e task coincidono con il perimetro previsto;
- identità e versione del tool coincidono con il catalogo corrente;
- schema e versione dei parametri coincidono;
- gli argomenti canonici sono esattamente quelli pianificati;
- tutte le receipt prerequisito sono presenti, integre e correlate;
- lo stato osservabile richiesto è ancora compatibile;
- la capability è ancora allowlisted e autorizzata;
- eventuali conferme umane richieste sono valide per questa specifica azione;
- la callback è disponibile nel dispatcher originale e rispetta timeout, limiti e policy.

Qualunque mismatch, campo mancante, receipt ambigua, cambiamento di versione o dubbio produce fallback al normale ragionamento. Non sono ammessi riuso approssimativo degli argomenti, widening dei permessi o retry ciechi.

Le guardie di HarnessMM sono controlli aggiuntivi, non sostituiscono le verifiche del dispatcher.

## 7. Stato persistente e isolamento

Lo stato HarnessMM deve essere separato per:
- agente (Goose o Mercury);
- sessione e task;
- versione del grafo;
- versione dei contratti e degli adapter;
- configurazione di valutazione.

Nessun database del Second Brain personale di Mercury diventa automaticamente il Persistent Bank di HarnessMM. Nessuna memoria Goose viene condivisa con Mercury.

Le receipt devono contenere dati minimi e sanitizzati. Argomenti sensibili, output integrali, percorsi personali e segreti non devono essere copiati nei grafi o nei report senza una policy specifica.

La persistenza locale non è un confine OS. Un processo con lo stesso UID Termux può mantenere accesso alle risorse dell'utente; worktree, ambienti ridotti e policy applicative non dimostrano isolamento.

## 8. Dipendenza upstream e provenienza

Fonte canonica corrente per la valutazione e la futura integrazione:
- [YuhuaJiang2002/HarnessMM](https://github.com/YuhuaJiang2002/HarnessMM) — repository mantenuto dall'autore, scelto perché alla verifica del 19 dicembre 2026 risultava il più aggiornato; pin osservato `e6d4f524c9ee7798d450cdf931c82b313cdee522`.
- [microsoft/HarnessMinusMinus](https://github.com/microsoft/HarnessMinusMinus) — implementazione ospitata da Microsoft, mantenuta come riferimento comparativo separato; pin osservato `03724aae4c43e4452563794a904081797e5336fb`.

I due repository non sono intercambiabili. Il pin canonico deve essere ricontrollato prima di checkout, installazione o integrazione.

Snapshot upstream consultato il 19 dicembre 2026:
- repository originale, branch main, commit **e6d4f524c9ee7798d450cdf931c82b313cdee522**;
- pyproject.toml: package harnessmm 0.2.0, Python **>=3.10,<3.15**, licenza Apache-2.0, dipendenze runtime core vuote;
- package.json: package JavaScript **private: true**, Node.js **>=22**, licenza Apache-2.0, versione dichiarata 0.1.0;
- il README richiede Node.js anche per gli adapter nativi/bank JavaScript.

Il campo private: true significa che il package JavaScript non va trattato come un normale package pubblicato e installabile dal registry npm. L'eventuale riuso deve partire da un checkout/versione controllata e da una verifica del packaging Python che include moduli .mjs.

La licenza dichiarata è Apache-2.0; prima di incorporare o ridistribuire file va verificata la presenza e la coerenza di LICENSE, NOTICE, attribuzioni e licenze delle integrazioni. La dipendenza preferita è upstream senza fork, se compatibilità e packaging lo consentono. Un fork è una scelta successiva motivata da patch necessarie e mantenute.

## 9. Integrazioni Termoose

Le integrazioni sono documentate separatamente:
- [Goose adapter](GOOSE_ADAPTER.md);
- [Mercury adapter](MERCURY_ADAPTER.md);
- [contratti Termoose](INTEGRATION_CONTRACTS.md).

Il supporto upstream per altri harness non dimostra la compatibilità con Goose o Mercury. Gli adapter sono da progettare e verificare.

## 10. Stato e non-obiettivi della prima fase

La prima fase è soltanto progettuale:
- nessuna installazione o dipendenza aggiunta;
- nessun fork o copia di sorgenti upstream;
- nessun adapter implementato;
- nessun EDG applicato ai loop reali;
- nessuna callback CCS eseguita;
- RSI disabilitato;
- nessuna modifica a Goose, Mercury, Termux o Android.

L'obiettivo immediato è stabilizzare SB/KB e i contratti host. È ammesso un prototipo HarnessMM con dispatcher mock e fixture sintetiche per validare i contratti, senza collegarlo agli agenti reali.
