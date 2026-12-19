# HarnessMM — valutazione, benchmark e gate

**Stato:** [PROPOSTA] — protocollo di valutazione Termoose; nessun benchmark Termoose eseguito.  
**Ambito:** criteri per decidere se HarnessMM produce un vantaggio netto su Goose e Mercury.

## 1. Principio

Non basta dimostrare che HarnessMM riduce le chiamate al modello o i token di una singola fase. Va misurato il costo totale del task e verificato che la qualità, la sicurezza e l'affidabilità non peggiorino.

I risultati pubblicati upstream sono evidenza relativa agli harness, ai modelli, ai benchmark e alle condizioni degli esperimenti originali. Non sono previsioni né risultati Termoose.

## 2. Metriche obbligatorie

Per ogni task e per l'intero corpus:
- tasso di successo e qualità del risultato;
- token input/output complessivi;
- chiamate al modello, tool call e callback sostituite;
- costo economico, quando applicabile;
- latenza totale e distribuzione dei tempi;
- numero e costo di fallback, retry e finalizzazione;
- errori, timeout, receipt mancanti o ambigue;
- decisioni riutilizzate, rifiutate e invalidate;
- falsi riusi e violazioni dei prerequisiti;
- overhead di authoring, selezione, controllo, persistenza e manutenzione EDG.

Il confronto deve includere l'intero ciclo: creazione/ottimizzazione dell'harness, controlli, fallback, esecuzione e finalizzazione. I costi di authoring/validation possono essere riportati separatamente, ma non nascosti.

## 3. Disegno sperimentale

- usare task sintetici deterministici per verificare prima la correttezza dei contratti;
- creare baseline senza HarnessMM e variante con HarnessMM sugli stessi task;
- mantenere invariati modello, prompt di base, tool, limiti e criteri di scoring;
- separare dataset di authoring/training, validation e test;
- congelare EDG e regole prima del test finale;
- usare task di test non visti durante l'ottimizzazione;
- includere casi negativi: stato cambiato, schema tool aggiornato, receipt mancante, argomenti alterati, permesso revocato, tool non disponibile, errore e timeout;
- riportare risultati per agente e famiglia di task, senza aggregare differenze importanti.

## 4. Gate progressivi

### G0 — Contratti SB/KB e host

Context Provider, Knowledge Reference, Execution Context, Tool Catalog e Execution Receipt sono definiti e revisionati. Le interfacce non dipendono da strutture interne HarnessMM.

### G1 — Prototipo sintetico

HarnessMM gira contro dispatcher mock e fixture locali sintetiche. Verificati GDR, CCS, certificati, fallback, mismatch e isolamento tra sessioni. Nessun tool reale.

### G2 — Mercury

Dopo la verifica del punto pre-modello e del dispatcher Mercury, prototipo non privilegiato. Nessuna automazione persistente o accesso a dati personali reali.

### G3 — Goose

Dopo la verifica del punto pre-dispatch interno e del dispatcher Goose. L'eventuale integrazione non apre i gate TAB e non abilita Goose nel bridge GitHub–Termux.

### G4 — Benchmark controllato

Confronto baseline/HarnessMM su task separati e rappresentativi. Richiesti successo non inferiore alla soglia concordata, nessuna regressione di sicurezza e vantaggio netto sui costi complessivi.

### G5 — RSI controllato

Solo dopo benchmark ripetibili: RSI su split authoring/training, selezione su validation, freeze e valutazione una tantum sul test. Ogni configurazione promossa è versionata, revisionata e rollbackable. RSI resta disabilitato fuori dall'ambiente di valutazione.

## 5. Criteri di stop

Interrompere il riuso e tornare al percorso host standard quando:
- una receipt è assente, corrotta, ambigua o non correlata;
- cambiano schema, policy, identità, sessione o stato richiesto;
- il dispatcher non può confermare l'autorizzazione corrente;
- il risultato non è misurabile o non è possibile distinguere successo da esito incerto;
- i risparmi token sono compensati da maggiore latenza, costo, errori o manutenzione;
- emerge qualsiasi bypass di permessi, conferme o capability.

## 6. Stato upstream e interpretazione dei benchmark

Il README upstream consultato il 19 dicembre 2026 riporta esperimenti su più benchmark e integrazioni con harness specifici. Le percentuali pubblicate sono da considerare risultati upstream, con il loro perimetro e protocollo; non vanno trasferite a Termoose.

La valutazione Termoose dovrà verificare anche la compatibilità reale dei pacchetti, la riproducibilità e i costi di adattamento per due host differenti. Nessun numero di risparmio è assunto come obiettivo garantito.

## 7. Stato

Nessun test, benchmark, installazione, adapter o modifica runtime è stato eseguito per questa proposta. Il prossimo passo consentito è la review dei contratti SB/KB e, se utile, un prototipo esclusivamente sintetico.
