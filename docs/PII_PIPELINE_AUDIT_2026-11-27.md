# Audit del percorso Rizzo-PII — 27 novembre 2026

## Esito sintetico

**Rizzo-PII è stato testato come microservizio standalone, ma non è integrato nel percorso di uscita verso i provider remoti.** L'utente ha scelto esplicitamente l'opzione A — microservizio Python separato. La cattura read-only del router del 26 novembre mostra che l'adapter PII era indipendente e non importato dal router; in seguito le chat documentano test del servizio e dell'adapter, ma non l'installazione del pacchetto d'integrazione né un gate PII pre-egress.

Il repository mantenuto non contiene al momento un'applicazione PII né un adapter collegato al dispatcher/provider. Le catture Library del 23 novembre mostravano soltanto estratti parziali. L'export v3 del 27 novembre acquisisce ora la famiglia sorgente completa del detector, pseudonimizzatore, gateway, adapter, servizio e test; non include però il checkpoint ONNX. Le chat del 23–25 novembre documentano inferenza ONNX riuscita in una prova storica; hash e presenza attuale del checkpoint restano non verificati. Non esiste quindi una protezione PII end-to-end da poter dichiarare operativa.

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

## 3. Evidenze aggiuntive dalle catture Library del 23 novembre e dall'export v3 del 27 novembre

Sono stati recuperati dalla Library due estratti di codice caricati il 23 novembre:

- **Testo incollato.txt** (23-11, 535 righe): contiene il benchmark contestuale sintetico, il sorgente di phone_detector.py e le prime 145 righe di pii_detector.py. Il detector importa numpy, onnxruntime e tokenizers, oltre a phone_detector; il path atteso del modello è ~/kai-ecosystem/models/rizzo-pii-onnx. L'estratto si interrompe all'inizio di PIIDetector.__init__, quindi non mostra il caricamento del modello, il metodo detect completo, le soglie o la pseudonimizzazione.
- **Testo incollato(1).txt** (23-11, 238 righe): contiene un estratto del router storico. Il metodo cloud() prepara il body e chiama cloud_request(body) senza uno stage PII visibile; il ramo principale chiama direttamente self.cloud(body). La funzione shadow() registra i primi 300 caratteri del testo utente in decisions.jsonl. L'estratto di relay/log_done mostra anche la raccolta di contenuto, tool call e reasoning per i log. Questo è un secondo riscontro indipendente, precedente alla cattura router del 26-11, della mancanza di un gate PII nell'egress.

### Architettura detector effettivamente visibile

Il codice disponibile permette di ricostruire soltanto una parte del detector:

- **PII model:** Python + ONNX Runtime + tokenizer; BIO entity extraction usa gli offset dei token per ricostruire gli span nel testo originale.
- **Telefono:** phone_detector.py usa regex per candidati, validazione phonenumbers con regione predefinita IT, protezione di URL/email e regole contestuali positive/negative. Le decisioni sono PHONE, NON_PHONE, AMBIGUOUS e NOT_VALID.
- **Merge:** combine_entities() considera sia PHONE sia AMBIGUOUS come candidati da anonimizzare; le entità ONNX sovrapposte vengono eliminate e sostituite dalla rilevazione telefonica.
- **Pseudonimizzazione:** nessun codice di sostituzione/reversibilità è visibile in questi due estratti. Il modulo pii_pseudonymizer citato dall'adapter nella cattura del 26-11 mancava dal bundle auditato.

### Benchmark contestuale: cosa prova e cosa non prova

Il file contiene uno script evaluate_pii_context.py con 24 casi sintetici contrastivi: 8 per TARGA, 8 per DOCID e 8 per ID_DOC, alternando contesto personale e contesto tecnico. Lo script esegue un'unica inferenza sul corpus concatenato e valuta gli span. **Nel materiale catturato non compare l'output del benchmark**, quindi non sono disponibili precision, recall o specificità osservate.

È inoltre presente una particolarità nello scoring: i casi BOUNDARY (label corretta ma span non esatto) incrementano un contatore separato, ma non entrano né in TP né in FP; la precision è calcolata come TP/(TP+FP), mentre il recall usa tutti i positivi nel denominatore e solo i TP esatti al numeratore. La precisione riportata sarebbe quindi ottimistica rispetto a una metrica di span esatto. Correggere lo scoring prima di usare quei numeri per una decisione.

Il benchmark copre soltanto targhe, numeri di fascicolo/protocollo e ID documento in contesti contrastivi. Non prova copertura per nomi, indirizzi, CF, IBAN, email, date o dati sanitari; il telefono è testato con esempi nel sorgente, ma il relativo output non è presente.

Riferimenti di riga delle catture Library: Testo incollato.txt:L1-L179 (benchmark), L180-L389 (phone_detector), L390-L535 (estratto pii_detector); Testo incollato(1).txt:L52-L61 (shadow/log testo), L129-L143 (cloud_request), L190-L195 (invio cloud diretto).

## 4. ZDR e priorità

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

Le catture Library del 23-11 forniscono codice parziale del detector e del router, ma non contengono la classe PIIDetector completa né il codice pseudonymizer. Per chiudere l'audit dell'adapter è ancora necessario ispezionare il bundle router originale termoose-router-audit-20261126-192451.tar.gz: la sintesi documentale consente di affermare che l'adapter non era integrato e che mancava una dipendenza, ma non permette di ricostruire il comportamento interno di ogni funzione.

Non sovrascrivere gli estratti Library né i file locali originali durante il recupero.

## 7. Stato finale

| Elemento | Stato al 27-11-2026 | Evidenza |
|---|---|---|
| Requisito privacy pre-egress | DECISIONE UTENTE | Parte 1, 22-10 |
| Modello Rizzo-PII 0.3B identificato | FONTE MODELLO; path ONNX atteso, checkpoint non verificato | Parte 1; Testo incollato.txt:L390-L535; deps/model-sources.yaml |
| Opzione A microservizio Python | DECISIONE UTENTE, implementazione differita | Parte 1:L17665-L17667; L17759-L17761 |
| Adapter sul dispositivo | PRESENTE NELLA CATTURA, non integrato | ROUTER_AUDIT_2026-11-26.md |
| Dipendenza pseudonymizer | ASSENTE DAL BUNDLE AUDITATO | ROUTER_AUDIT_2026-11-26.md, sezione 2 |
| Suite PII | NON ESEGUITA | ROUTER_AUDIT_2026-11-26.md, sezione 2 |
| Sorgenti PII nel workspace Termux | ACQUISITI NEL V3; checkpoint e test funzionali non verificati | TERMUX_EXPORT_V3_AUDIT_2026-11-27.md |
| Pipeline nel router mantenuto | ASSENTE | tree del repository main al 27-11; export v3 non prova integrazione; Testo incollato(1).txt:L129-L143 e L190-L195 |
| Protezione log | NON IMPLEMENTATA NEL ROUTER STORICO | ROUTER_AUDIT_2026-11-26.md, sezione 3 |
| Egress fail-closed end-to-end | NON VERIFICATO | nessun test runtime |
| Convergenza knowledge base PII | PARZIALE | sorgenti acquisiti; checkpoint, dipendenze e test funzionali mancanti |

**Conclusione aggiornata al 27-11:** la decisione architetturale è chiara e l'export v3 rende disponibile la famiglia completa dei sorgenti PII, superando il precedente gap di acquisizione del codice. Restano non verificati checkpoint/tokenizer, dipendenze, inferenza, test funzionali, collegamento al router e gate egress fail-closed. La pipeline end-to-end non è presente né verificata. Rizzo-PII resta un gap reale di privacy per ogni percorso che invia dati a provider remoti; la ZDR di Groq non chiude questo gap.


## Addendum — evidenze dalle 58 chat OpenAI esportate il 27 novembre

Questo addendum aggiorna le conclusioni basate sulle sole catture parziali del 23 novembre e sull'audit read-only del 26 novembre. Le evidenze seguenti sono test storici riportati nelle conversazioni, non una verifica live eseguita durante la migrazione.

### Servizio standalone

Le conversazioni Rizzo-PII del 22–25 novembre documentano:
- servizio Python `pii_service.py` avviato su `127.0.0.1:8098`, con autenticazione Bearer tramite `KAI_PII_KEY`;
- endpoint `/health`, `/v1/prepare`, `/v1/restore` e `/v1/discard`;
- caricamento lazy del modello; la prova E2E riporta `model_loaded: true`;
- 14/14 test del servizio e 6/6 test dell'adapter riportati superati;
- test E2E sintetico superato: rilevamento email/telefono, pseudonimizzazione, simulazione risposta remota, ripristino esatto e token monouso; `pending_requests: 0` al termine.

Questi risultati superano la precedente affermazione che il checkpoint non fosse mai stato verificato: l'inferenza è stata verificata storicamente in quella sessione. Non sono però disponibili in questo audit hash del checkpoint, prova della sua presenza attuale o un nuovo avvio del servizio.

### Pacchetti d'integrazione router

Le chat documentano più iterazioni ZIP preparate dall'assistente, tra cui `kai-pii-integration.zip`, `kai-pii-integration-proposta.zip`, `kai-pii-integration-review-final.zip`, `kai-pii-integration-v2.zip`, `kai-pii-integration-final.zip` e `kai-rizzo-pii-integration-review.zip`. I nomi identificano artefatti conversazionali, non sorgenti installati o presenti nel repository.
- `kai-pii-integration-final.zip` riporta 11/11 test, compilazione Python, sintassi Bash e simulazione installer superate;
- la successiva `kai-rizzo-pii-integration-review.zip` riporta 8 verifiche, con detector sintetico e provider simulato;
- i design descrivono fail-closed, pseudonimizzazione di messaggi/tool arguments, restore JSON/SSE, logging minimizzato, backup e rollback.
Le iterazioni precedenti non vanno considerate automaticamente equivalenti alla versione finale o come patch applicate.

**L'installazione non è stata completata.** La conversazione in cui l'utente chiede di installare lo ZIP termina con l'assistente che segnala di non avere l'allegato effettivo disponibile e chiede di non eseguire comandi. L'audit router del 26 novembre e il tree GitHub non mostrano un gate PII integrato. Nessuna chiamata reale a Groq o altro provider remoto dimostra l'egress protetto.

### Conseguenze per la valutazione

- La porta 8098 va registrata come assegnazione storica testata, non come listener attuale.
- Il microservizio e il relativo adapter vanno revisionati e migrati in una PR separata, non copiati automaticamente.
- La prova standalone non soddisfa i gate di sicurezza: ogni route cloud deve attraversare il gate, i guasti devono bloccare l'egress e i log non devono contenere testo originale o mapping.
- La decisione Opzione A resta valida; non riaprire Opzione B come default.

### Stato aggiornato

| Elemento | Stato dopo l'export chat |
|---|---|
| Microservizio Python | TESTATO STORICAMENTE in standalone |
| Inferenza ONNX | TESTATA STORICAMENTE; checkpoint/hash attuale non verificato |
| Suite servizio | 14/14 riportati superati |
| Suite adapter | 6/6 riportati superati |
| E2E sintetico prepare/restore | Superato; restore esatto e token monouso |
| Pacchetto integrazione | Testato su copie/mock; installazione non completata |
| Router Termux storico | Nessun gate PII dimostrato |
| Router Termoose mantenuto | Nessuna integrazione PII nel tree GitHub |
| Egress fail-closed reale | Non verificato |
| Stato processo/porta corrente | Non verificato live |
