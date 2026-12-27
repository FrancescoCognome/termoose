# Language Manager e traduzione

**Stato:** CANONICO

## Principio

La lingua va selezionata in funzione del modello, del compito, delle fonti, del destinatario e del costo della traduzione. L'italiano resta la lingua dell'utente, ma non deve essere imposta a ogni passaggio interno.

## Strategie

- Italiano end-to-end quando il modello è competente.
- Inglese end-to-end quando il modello è sensibilmente più efficace in inglese.
- Lingua originale delle fonti per preservare documenti e terminologia.
- Inglese intermodello quando i modelli coinvolti rendono meglio.
- Traduzione in ingresso o in uscita, se utile.
- Traduzione selettiva di query, campi o passaggi.
- Nessuna traduzione quando il destinatario comprende sufficientemente la lingua sorgente.

## Index-Translate

Index-Translate-2B è il candidato per traduzione interattiva; Index-Translate-9B per lavori differiti/offline, se le risorse sono disponibili. Entrambi risultano pianificati, non integrati nella baseline.

La traduzione può consumare RAM, token e tempo, introdurre errori o perdere sfumature e alterare terminologia, numeri o nomi propri.

## Esempio AILO -> MiniCPM

Se AILO produce un dossier in italiano e MiniCPM lavora meglio in inglese, confrontare: output inglese diretto da AILO; traduzione con Index-Translate; passaggio dell'originale e traduzione delle sole parti necessarie. La scelta deriva da benchmark end-to-end.

## Protocollo e contenuto

Separare lingua del protocollo e lingua dei valori. Un JSON può avere chiavi inglesi e contenuti italiani. Non tradurre codice, comandi, percorsi, identificatori, chiavi JSON, nomi tool, parametri, URL, hash, versioni e citazioni letterali.

## Language Policy Engine

Il Language Manager, coordinato da d1, dovrebbe selezionare policy da un catalogo finito e versionato. Conservare benchmark per comprensione, generazione, tool calling, fedeltà tecnica e latenza nelle diverse lingue.