# Audit del percorso Rizzo-PII — 27 novembre 2026

## Esito sintetico

**Rizzo-PII non è integrato nel percorso di uscita verso i provider remoti.** L'utente ha scelto esplicitamente l'opzione A — microservizio Python separato — da realizzare in una fase successiva. La cattura read-only del router del 26 novembre mostra che l'adapter PII presente sul dispositivo era indipendente e non importato dal router; inoltre mancava una sua dipendenza e la suite PII non è stata eseguita.

Il repository mantenuto non contiene al momento un'applicazione PII né un adapter collegato al dispatcher/provider. Il modello è registrato come sorgente pianificata, non come checkpoint installato o servizio attivo. Non esiste quindi una protezione PII end-to-end da poter dichiarare operativa.

## 1. Requisito e decisione dell'utente

La cronologia iniziale definisce un confine preciso:

- Rizzo-PII non deve stare tra l'utente e l'interfaccia conversazionale di Kai.
- Deve intervenire prima che dati personali vengano inviati a servizi remoti.
- Il risultato deve mantenere la possibilità di ricostruire localmente i valori originali, senza consegnare la mappatura al provider.

Riferimenti: Kai + Goose - Parte 1.md, righe 407–485 e 17430–17438.

La ricognizione del modello ha stabilito che Rizzo-PII 0.3B è un modello di token classification (backbone mmBERT/ModernBERT), non un modello generativo GGUF caricabile con llama.cpp. Sono state confrontate due opzioni:
- **Opzione A:** microservizio Python separato con runtime Transformers o ONNX Runtime.
- **Opzione B:** runtime C++ separato privacy-filter.cpp con un modello GGUF che usa un'architettura dedicata, non il backend llama.cpp standard.

L'utente ha scelto in modo esplicito l'opzione A e ha rimandato l'implementazione: “Va bene, Rizzo-PII dopo con l'opzione A.” La stessa conferma ricompare più avanti nella conversazione.

Riferimenti: Parte 1:L17542-L17600; decisione utente Parte 1:L17665-L17667 e L17759-L17761.

**Conseguenza:** l'opzione B non è la direzione approvata; non va riaperta come default senza una nuova decisione dell'utente. L'opzione A è una decisione architetturale, non una prova che il microservizio sia stato installato.

## 2. Evidenze sullo stato al 26 novembre

L'audit read-only del router del 26 novembre riporta:

1. router.py, ask-router.py, pii_router_adapter.py e un test PII superavano la compilazione Python;
2. la suite PII non è stata eseguita perché il bundle non conteneva il modulo pii_pseudonymizer importato dall'adapter;
3. pii_router_adapter.py era indipendente e non importato da router.py;
4. di conseguenza, l'adapter non pseudonimizzava il traffico del router storico;
5. il router registrava estratti del testo utente, risposte, reasoning e tool call nei log, senza una redazione PII integrata;
6. l'audit non ha effettuato test funzionali end-to-end né modifiche al dispositivo.

Fonte canonica: docs/ROUTER_AUDIT_2026-11-26.md, sezioni 2, 3 e 6. La cattura originale è identificata in docs/SOURCE_REGISTER.md come termoose-router-audit-20261126-192451.tar.gz.

La ricerca sul repository mantenuto al 27 novembre mostra:
- deps/model-sources.yaml elenca Rizzo-PII 0.3B con stato planned_model_source_reference;
- non è presente una directory applicativa privacy/PII sotto apps/;
- i moduli in apps/router/ non includono un adapter PII o uno stage di pseudonimizzazione;
- docs/ROUTER_AUDIT_2026-11-26.md conserva il rilievo di non-integrazione.

Questo controllo del tree GitHub non prova l'assenza di eventuali file locali fuori dal repository; prova soltanto che la pipeline non è parte del codice mantenuto versionato.

## 3. ZDR e priorità

La memoria del 20 novembre registra che l'utente aveva abbassato la priorità di Rizzo-PII perché il piano Groq era descritto come ZDR. Questo spiega il rinvio temporaneo, ma non equivale a una decisione di rinunciare al filtro.

ZDR di un singolo provider non è una protezione universale:
- non copre automaticamente provider diversi;
- non redige i log locali del router;
- non impedisce che dati personali siano inclusi in tool call, reasoning o output;
- non sostituisce il controllo del flusso dati e della retention.

Fonte: Memoria Claude.txt, scheda Agenda Mindwtr e scheda Goose ROUTER; audit router 26-11, sezione 3.

## 4. Flusso da implementare — proposta tecnica, non stato corrente

Il flusso coerente con la decisione dell'utente è:

1. Il messaggio originale entra nel router locale.
2. Il router identifica quali destinazioni richiedono un passaggio remoto.
3. Prima dell'egress, il microservizio locale rileva le entità PII e produce testo pseudonimizzato più una mappatura locale.
4. Solo il testo pseudonimizzato viene inviato al provider remoto.
5. La risposta remota torna al router locale.
6. Il router ripristina i valori originali solo dove necessario, dopo validazione e prima della presentazione all'utente o dell'esecuzione di un'azione autorizzata.
7. Mappatura e valori originali restano locali e non vengono inclusi in richieste, telemetria o log remoti.

Questa è una proposta di flusso da tradurre in un contratto verificabile. Non afferma che l'attuale adapter implementi tutti questi passaggi.

### Invarianti di sicurezza da mantenere

- **Fail closed sull'egress:** se il detector non è disponibile, va in timeout o restituisce un risultato non interpretabile, non inviare silenziosamente il testo originale a un provider remoto. Applicare una scelta esplicita: blocco, richiesta di consenso o modalità locale.
- **Mappatura solo locale:** mai inviare al provider il dizionario placeholder → valore originale.
- **Scope della mappatura:** isolare la mappatura per richiesta o conversazione e impedire collisioni tra sessioni.
- **Copertura dei payload:** ispezionare testo, messaggi, tool call e argomenti prima dell'egress; non limitarsi al solo campo content.
- **Risposte e streaming:** non reidratare placeholder arbitrari o non appartenenti alla richiesta; verificare la presenza dei placeholder e gestire output frammentati senza rilasciare dati parziali non controllati.
- **Log:** minimizzare o redigere testo, reasoning, tool call, identificativi e mappature; definire retention e permessi locali.
- **Auditabilità:** registrare esito del detector, categorie, policy applicata e destinazione, evitando di registrare il valore personale in chiaro.
- **Separazione UI:** il filtro opera sul confine di rete verso servizi remoti, non deve riscrivere la conversazione locale mostrata all'utente.

## 5. Piano di verifica prima dell'integrazione

La seguente sequenza è proposta. Non è stata eseguita.

### A. Recupero e inventario della baseline

- Recuperare la copia esatta di pii_router_adapter.py e pii_pseudonymizer.py, le dipendenze, il test PII e i relativi manifest dal bundle read-only del 26-11.
- Registrare hash, versioni, modelli/tokenizer, runtime e dipendenze.
- Identificare tutte le importazioni e le chiamate effettive; distinguere codice presente, codice testato e codice collegato.
- Ripetere i test su fixture sintetiche, senza dati personali reali.

### B. Contratto del microservizio

Definire input/output versionati, per esempio:
- testo sorgente;
- testo pseudonimizzato;
- entità rilevate con categoria e intervalli;
- mappatura locale opaca e non serializzabile verso provider;
- stato detector, confidenza e motivi di rifiuto.

Il contratto deve specificare encoding, limiti dimensionali, timeout, errori, categorie supportate, gestione sovrapposizioni e versioni del modello.

### C. Dataset sintetico e scoring

Creare fixture italiane con:
- codice fiscale, IBAN, email, telefono, indirizzo;
- nomi e organizzazioni;
- date, luoghi e identificativi;
- più entità nella stessa frase;
- omonimie, falsi positivi, testo non-PII e casi ambigui;
- Unicode, punteggiatura, newline, JSON e tool call.

Misurare precision, recall e F1 per categoria, oltre alla correttezza degli offset e alla reversibilità. Le prestazioni dichiarate dalla model card non vanno assunte come prestazioni sul dataset reale dell'utente.

### D. Test d'integrazione

- Verificare che ogni provider remoto passi dal medesimo gate.
- Provare detector assente, timeout, errore, output invalido e placeholder alterati.
- Verificare che nessun payload non redatto raggiunga un provider in caso di errore.
- Provare risposte non-streaming e SSE, tool call e continuazioni multi-turno.
- Verificare che i log non contengano valori originali né mappature.
- Verificare che l'utente possa scegliere consapevolmente di non inviare la richiesta al cloud.

### E. Gate di promozione

Non collegare il servizio al router finché:
- il contratto è versionato;
- i test sintetici sono ripetibili;
- la mappatura è confinata localmente;
- il fail-closed è verificato;
- ogni route cloud è coperta;
- log e retention sono definiti;
- un test end-to-end dimostra che il provider riceve soltanto il testo pseudonimizzato.

## 6. Gap documentali e sorgenti mancanti

Per chiudere l'audit del codice adapter è necessario ispezionare il bundle router originale, non soltanto la sintesi in docs/ROUTER_AUDIT_2026-11-26.md. Il bundle non è disponibile tra gli allegati montati in questa sessione; la sintesi documentale consente di affermare che l'adapter non era integrato e che mancava una dipendenza, ma non permette di ricostruire qui il comportamento interno di ogni funzione.

La prossima acquisizione necessaria è quindi il bundle termoose-router-audit-20261126-192451.tar.gz o una copia esatta dei moduli PII con dipendenze e test. Non modificare o sovrascrivere i file locali originali durante il recupero.

## 7. Stato finale

| Elemento | Stato al 27-11-2026 | Evidenza |
|---|---|---|
| Requisito privacy pre-egress | DECISIONE UTENTE | Parte 1, 22-10 |
| Modello Rizzo-PII 0.3B identificato | FONTE MODELLO | Parte 1, 15–16-11; deps/model-sources.yaml |
| Opzione A microservizio Python | DECISIONE UTENTE, implementazione differita | Parte 1:L17665-L17667; L17759-L17761 |
| Adapter sul dispositivo | PRESENTE NELLA CATTURA, non integrato | ROUTER_AUDIT_2026-11-26.md |
| Dipendenza pseudonymizer | ASSENTE DAL BUNDLE AUDITATO | ROUTER_AUDIT_2026-11-26.md, sezione 2 |
| Suite PII | NON ESEGUITA | ROUTER_AUDIT_2026-11-26.md, sezione 2 |
| Pipeline nel router mantenuto | ASSENTE | tree del repository main al 27-11 |
| Protezione log | NON IMPLEMENTATA NEL ROUTER STORICO | ROUTER_AUDIT_2026-11-26.md, sezione 3 |
| Egress fail-closed end-to-end | NON VERIFICATO | nessun test runtime |
| Convergenza knowledge base PII | PARZIALE | audit presente, codice e test mancanti |

**Conclusione:** la decisione architetturale è chiara, ma l'implementazione non è presente né verificata. Rizzo-PII resta un gap reale di privacy per ogni percorso che invia dati a provider remoti; la ZDR di Groq non chiude questo gap.
