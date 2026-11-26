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
- Completate le revisioni statiche di router-v4.py e agenda-v2.py; documentati i rischi e i test necessari senza eseguire il codice.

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

Il repository corretto è stato identificato: https://github.com/DioNanos/termsearch, checkout locale riportato ~/termsearch, versione 0.3.16. Il codice remoto è stato ispezionato: esistono già motore multi-provider, AI orchestrator a due fasi, provider OpenAI-compatible, fetch SSRF-safe e SSE. Il runtime Qwen locale è stato testato storicamente su 127.0.0.1:8093, Q4_0, contesto 8192, -ngl 99, reasoning attivo.

Restano da implementare o consolidare:
- integrazione d1-omni-600M e fallback d1-3B;
- routing per ruoli AILO, Obsessive e Qwen;
- Quick/Balanced/Deep ed escalation;
- schema JSON 1.0 e validazione server-side;
- passaggio dei parametri reasoning Qwen dal client OpenAI-compatible;
- prompt integrali e test di regressione;
- adapter Tavily, se confermato tra i provider da usare.

AILO e Obsessive risultavano non installati al 25 novembre; nessun audit live è stato eseguito in questa fase.

### Dipendenze

Restano da identificare gli URL esatti dei checkout storici llama.cpp-spark e Shevery, oltre all'upstream previsto per timestral.cpp. I pin Git devono essere rilevati dal dispositivo o dal repository originale, non dedotti.

## Gate prima dell'uso operativo

- Nessuna sostituzione di file su Termux prima del confronto con il live.
- Nessun avvio/arresto di processi in questa fase.
- Nessuna credenziale, snapshot personale o log privato nel repository.
- Ogni ricostruzione deve includere provenienza, hash, limiti e rollback.
