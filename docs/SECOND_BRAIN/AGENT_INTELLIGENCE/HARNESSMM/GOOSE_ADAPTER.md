# HarnessMM — adapter Goose

**Stato:** [PROPOSTA] — analisi del punto d'integrazione; nessuna modifica a Goose e nessun adapter implementato.  
**Ambito:** valutazione di un'integrazione HarnessMM nel loop agentico Goose.

## 1. Contesto host

Goose è un agente esterno, scritto in Rust, con un proprio loop agentico e un proprio dispatcher di estensioni/tool. HarnessMM upstream non fornisce un adapter Termoose/Goose già pronto.

L'integrazione deve preservare il loop e il dispatcher originali. HarnessMM non può diventare un percorso alternativo per eseguire shell o tool.

## 2. Punto d'integrazione necessario

GDR/CCS devono intervenire in un punto in cui l'host possa:
- identificare la richiesta del modello e il confine tra due step;
- confrontare la decisione proposta con il contesto e il catalogo tool correnti;
- decidere se la richiesta successiva può essere sostituita;
- chiedere al dispatcher Goose l'esecuzione dell'azione tipizzata;
- ricevere e correlare la receipt reale prima di proseguire.

Gli hook puramente osservativi o eseguiti dopo il completamento del tool non bastano per sostituire la chiamata di ragionamento precedente all'azione. La sola disponibilità di estensioni MCP non fornisce il controllo sul ciclo decisionale necessario a CCS.

## 3. Opzioni da verificare

1. **Punto d'estensione interno upstream:** verificare API e stabilità del loop Goose alla versione scelta. Preferibile se consente di intercettare in modo supportato la decisione prima del dispatch.
2. **Adattatore ausiliario Node.js:** possibile solo se il protocollo host espone un confine sincrono/asincrono chiaro e mantiene il dispatcher Goose come esecutore. Il sidecar non deve diventare un secondo dispatcher.
3. **Proxy del modello o del tool:** non adottare come scorciatoia se perde identità, receipt, policy o semantica delle chiamate.

Non è ancora scelta un'opzione. Se non esiste un punto d'integrazione sufficientemente stabile, l'adapter Goose deve restare sospeso o richiedere una patch upstream revisionata.

## 4. Vincoli

- nessuna invocazione automatica Goose da TAB;
- nessuna relazione di controllo tra HarnessMM e TAB;
- nessun task GitHub ricevuto da HarnessMM;
- nessun accesso aggiuntivo a shell, filesystem, rete o Android;
- dispatcher, capability policy, conferme e limiti Goose restano autoritativi;
- le receipt devono essere prodotte dal dispatcher effettivo, non simulate dall'adapter;
- sessioni, EDG e stato persistente Goose restano separati da Mercury.

Il fatto che Goose sia opzionale/hard-disabled nel percorso TAB corrente non impedisce di documentarne una possibile integrazione manuale futura, ma non ne autorizza l'attivazione.

## 5. Gate specifici

Prima del prototipo:
- fissare versione e commit Goose;
- leggere loop agentico, API tool/extension e punti di hook della versione esatta;
- dimostrare un'intercettazione pre-dispatch con fixture sintetiche;
- dimostrare che una callback passa dal dispatcher Goose e produce una receipt correlata;
- dimostrare fallback al modello su mismatch, timeout, errore e tool non eleggibile;
- testare che HarnessMM non possa aggirare policy o ottenere capability aggiuntive.

Nessuna prova sul dispositivo o modifica al repository upstream è inclusa in questa tranche documentale.
