# Stato della ricostruzione

**Aggiornato:** 26 novembre 2026.  
**Metodo:** fonti caricate, memoria di progetto e repository GitHub. Nessun audit live di Termux eseguito in questa fase.

## Completato

- Corretto il framing del progetto: Termoose è l'ecosistema; Kai non è un componente implementato.
- Registrato TermSearch come sottoprogetto di Termoose, distinto dal router operativo Goose.
- Aggiornati README, architettura e documentazione TermSearch.
- Creato il registro leggibile delle dipendenze esterne e ampliato il manifesto YAML.
- Ricostruito il comportamento documentato del router: Goose/Groq coordinator, MiniCPM worker, rate limiting, sequenzializzazione, dieta condizionata d1, shadow logging e limiti della guardia.
- Mantenuti separati gli snapshot di codice storici e le implementazioni operative.

## Non ancora completato

### Router Goose

L'archivio contiene router-v4.py, ma la cronologia prosegue con patch successive. Le fonti documentano prove riuscite fino al 22 novembre, ma il file finale completo non è ancora stato ricostruito in modo deterministico. Non promuovere router-v4.py come versione attuale.

Passaggi da completare:
1. estrarre e ordinare tutti i blocchi di patch dal sorgente Parte 2;
2. applicarli in una copia di lavoro, controllando ogni precondizione;
3. confrontare il risultato con i log e i test descritti;
4. eseguire controlli statici e test con fixture sintetiche;
5. archiviare il risultato come ricostruzione storica, non come runtime certificato.

### Agenda

agenda-v2.py è conservato come snapshot storico. Prima della promozione occorre revisione statica di merge/revisioni, backup, scritture, verifica post-write, gestione date/timezone e fallback rish/ADB. Non usare dati personali reali per i test.

### TermSearch

L'architettura è documentata: hybrid, balanced, AILO per classificazione/espansione query e Qwen 3.5 0.8B per sintesi. Restano da recuperare dal repository e dalla conversazione originale:
- URL Git corretto del repository;
- prompt definitivi;
- schema JSON completo;
- implementazione Node.js;
- nome esatto del GGUF/quantizzazione e parametri runtime;
- provider effettivamente integrati e relativi timeout/budget;
- test e benchmark.

Il nome TermSearch restituisce repository GitHub omonimi; non è stato scelto arbitrariamente un repository di terzi.

### Dipendenze

Restano da identificare gli URL esatti dei checkout storici llama.cpp-spark e Shevery, oltre all'upstream previsto per timestral.cpp. I pin Git devono essere rilevati dal dispositivo o dal repository originale, non dedotti.

## Gate prima dell'uso operativo

- Nessuna sostituzione di file su Termux prima del confronto con il live.
- Nessun avvio/arresto di processi in questa fase.
- Nessuna credenziale, snapshot personale o log privato nel repository.
- Ogni ricostruzione deve includere provenienza, hash, limiti e rollback.
