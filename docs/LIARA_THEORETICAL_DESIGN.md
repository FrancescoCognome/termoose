# Progettazione teorica per recuperare Liara-EuroLLM in Termoose

**Stato:** [DESIGN] — progettazione teorica; nessun test eseguito su Termux e nessuna modifica al runtime  
**Data:** 26 novembre 2026  
**Modello di riferimento:** Liara-EuroLLM-1.7B Q8_0  
**Revisione upstream analizzata:** `adoslabsproject-gif/Liara-toolkit@4b9df4dcc0a7d00ec590f6d7b662867636f5c62a`

Questo documento precede deliberatamente qualsiasi nuova prova sul telefono. Definisce come Termoose dovrebbe integrare il modello e le idee architetturali del toolkit, distinguendo ciò che è documentato nel codice upstream dalle decisioni progettuali proposte per Termoose.

Non è un porting del toolkit Rust/Tauri. Il runtime previsto resta Node.js e llama.cpp resta il motore d'inferenza.

## 1. Diagnosi di partenza: il problema non è il formato della tool call

Le prove storiche in `Kai + Goose — Parte 2` mostrano tre comportamenti distinti:

1. Con uno schema sperimentale `crea_evento(data, ora, titolo, luogo)`, Liara ha collocato il testo dell'evento nel campo `data`, ha perso altri campi e non ha prodotto correttamente entrambi gli eventi.
2. Con uno schema sperimentale a campo singolo `aggiungi_agenda(richiesta)`, ha comunque ridotto una richiesta con due impegni al solo testo «palestra» e ha abbreviato «comprare il latte» in «comprare latte».
3. Con il campo semplice `meteo(citta)`, ha invece restituito correttamente «Milano».

Il modello emetteva il marker `<tool_call>` e JSON leggibile: il protocollo di base funzionava. Il difetto osservato era la selezione/compilazione semantica degli argomenti, non un semplice errore di parsing.

**Conseguenza:** aggiungere GBNF o rendere il JSON più rigido, da solo, non può correggere un valore semanticamente assegnato al campo sbagliato, un evento omesso o un testo abbreviato. La grammatica può impedire un JSON malformato; non può insegnare al modello che `"palestra"` non è una data.

Un'altra correzione rispetto alle ipotesi iniziali: il campo di testo libero unico non è una soluzione già dimostrata. È stato provato e ha comunque perso contenuto. Può restare una modalità di trasporto solo se il runtime conserva separatamente la richiesta originale e non si fida della copia generata dal modello.

## 2. Cosa insegna davvero Liara Toolkit

Riferimenti primari, tutti fissati alla revisione indicata sopra:

- [ARCHITECTURE.md](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/ARCHITECTURE.md)
- TOOLS.md (riferimento upstream citato nella baseline; file non disponibile alla revisione fissata, quindi non verificato)
- [ToolRegistry](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/tools/registry.rs)
- [ReAct loop](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/agent/agent_loop.rs)
- [Prompt formatter](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/agent/format.rs)
- [Tool-call parser](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/agent/parse.rs)
- [Streaming router](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/agent/stream.rs)
- [MCP host](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/mcp.rs)
- [dump_tools](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/bin/dump_tools.rs) e [dump_prompt](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/bin/dump_prompt.rs)

### 2.1 Il principio più importante: training == runtime

Il toolkit tratta il catalogo reale degli strumenti e il system prompt come contratti, non come documentazione informale:

- `ToolRegistry` è la fonte delle definizioni operative;
- `dump_tools` esporta le definizioni dal codice;
- `dump_prompt` esporta il prompt realmente usato;
- i generatori del dataset devono usare gli stessi artefatti, evitando copie scritte a mano;
- schema, ordine dei campi, descrizioni e formato di serializzazione fanno parte del contratto.

**Applicazione a Termoose:** non dobbiamo inventare nomi e schemi plausibili come `crea_evento` se il modello è stato addestrato su un diverso contratto. Prima si ricostruisce il contratto nativo del modello; poi si costruisce un adapter che lo traduce nelle API interne di Termoose.

Il contratto deve essere versionato e identificabile tramite hash. Prompt, parser, validatore, generatore di grammatica e adapter devono derivare dalla stessa definizione.

### 2.2 Il catalogo è un'interfaccia di compatibilità, non solo un elenco

Nel toolkit ogni tool ha almeno nome, descrizione e JSON Schema. Il registro aggiunge comportamento, esecuzione, categoria, sensibilità e descrizione dell'azione da autorizzare.

Per Termoose propongo una separazione a due livelli:

- **Liara Compatibility Registry:** espone al modello esclusivamente i nomi e gli schemi che il modello si aspetta.
- **Termoose Internal Registry:** contiene le capacità reali e i contratti interni, indipendenti dal modello.

Un adapter traduce la chiamata compatibile Liara nell'operazione Termoose. Il modello non deve conoscere dettagli di rish, ADB, Mindwtr, WebDAV, filesystem o API interne.

Non si devono rinominare i tool nativi né cambiare i campi per comodità Termoose. Se il modello chiama un tool nativo non ancora supportato, il runtime restituisce un errore esplicito e non simula un successo.

### 2.3 Selezione contestuale degli strumenti

Il toolkit non espone sempre tutti gli strumenti. Il registro classifica i tool per categoria e seleziona le famiglie pertinenti alla richiesta. Il loop considera gli ultimi tre messaggi utente per non perdere il contesto nei follow-up ellittici; le guardie d'intento e il tool-forcing si applicano invece alla richiesta corrente.

Il prompt e la GBNF vengono costruiti sullo stesso sottoinsieme: il modello vede e può chiamare gli stessi strumenti.

**Adattamento proposto:**
- mantenere categorie e selezione deterministica;
- considerare il contesto recente per follow-up come «e domani?»;
- introdurre regole di forcing solo per intenti inequivocabili e con argomenti estratti in modo sicuro;
- non attivare la selezione ridotta finché non è stato chiarito se il catalogo ridotto corrisponde al regime di training di Liara-EuroLLM.

Quest'ultimo punto è importante: nel codice upstream sono presenti commenti che segnalano un drift tra dataset con catalogo completo e runtime con catalogo selezionato/compatto. Non dobbiamo riprodurre quel drift.

### 2.4 ReAct: una chiamata, un risultato, un nuovo passo

Il loop upstream segue questo schema:

1. genera la risposta;
2. rileva una tool call;
3. applica il consenso, se necessario;
4. valida ed esegue il tool;
5. restituisce il risultato tramite `<tool_response>`;
6. ripete il ciclo, fino a cinque passi;
7. produce la risposta finale.

Per Termoose propongo di mantenere il ciclo sequenziale: una chiamata per iterazione, un risultato associato alla chiamata, poi una nuova generazione. Il limite iniziale può essere 5 come upstream, ma deve essere configurabile e accompagnato da limiti di tempo, token e ripetizione.

Non si deve interpretare una frase che nomina un tool come una chiamata effettiva: serve il marker e un payload parsabile.

### 2.5 GBNF e validazione: due barriere diverse

Il toolkit genera una grammatica GBNF dal JSON Schema. La grammatica è specifica per tool: associa il nome del tool al suo oggetto `arguments`, impone i campi obbligatori e limita il modello ai tool selezionati. È attivata quando comincia il blocco `<tool_call>`.

Il registro esegue comunque una validazione indipendente prima del dispatch. Il codice upstream documenta anche un fix per escludere i caratteri di controllo grezzi dalle stringhe JSON, così newline e contenuti multi-riga devono essere serializzati con escaping.

**Proposta Termoose:**
- GBNF è un miglioramento facoltativo, non il fondamento della correttezza;
- validazione Node.js obbligatoria anche quando la generazione è vincolata;
- validazione stretta dei campi obbligatori, tipi, valori ammessi e campi sconosciuti;
- rifiuto di JSON troncato, tool non registrati e payload fuori limite;
- escaping e test dedicati per newline, virgolette, backslash e caratteri di controllo.

La grammatica non sarà considerata una soluzione al difetto storico di Liara: non verifica la verità semantica dei valori.

### 2.6 Forcing, intent guards e streaming

Il toolkit aggiunge regole deterministiche per casi in cui il modello piccolo tende a descrivere un'azione invece di chiamarla (ad esempio URL esplicito → fetch) e guardie per disambiguare intenti vicini. Inoltre intercetta lo stream per non mostrare all'utente il JSON interno della tool call o il reasoning non destinato alla risposta.

Per Termoose:
- introdurre forcing solo quando il dato necessario è già disponibile o è stato estratto da una componente affidabile;
- usare intent guards per impedire, ad esempio, di confondere una ricerca locale con una ricerca web;
- mantenere una macchina a stati per lo streaming, così marker parziali e JSON delle tool call non finiscono nella chat;
- non mostrare «fatto» finché l'adapter non restituisce un esito reale.

### 2.7 Sicurezza, consenso e strumenti dinamici

Nel toolkit il consenso è imposto dal runtime: i tool sensibili si fermano in attesa della decisione dell'utente; il timeout nega l'operazione e le autorizzazioni possono essere memorizzate per tool. I tool MCP vengono scoperti a runtime, ma sono tutti dietro consenso; il client MCP ha un timeout.

Termoose deve mantenere la stessa separazione:
- il modello propone, il runtime autorizza;
- il consenso deve essere legato all'azione concreta e ai suoi argomenti, non a una generica frase del modello;
- invio, cancellazione, scrittura e azioni esterne richiedono policy esplicite;
- ogni tool ha timeout, limiti e classificazione di rischio;
- MCP è una fase successiva, con allowlist, isolamento e consenso predefinito.

## 3. La discrepanza da risolvere prima di dichiarare compatibilità

La revisione upstream è preziosa, ma non va trattata come un contratto perfettamente coerente e automaticamente identico al training di Liara-EuroLLM-1.7B.

Nella revisione analizzata:
- `ARCHITECTURE.md` descrive 24 tool built-in;
- `TOOLS.md` dichiara 30 strumenti;
- il costruttore `ToolRegistry::build` nel codice contiene 35 definizioni `Box::new`, quindi non coincide con i conteggi documentali;
- commenti in `registry.rs` segnalano un `tools_catalog.json` committato non aggiornato e un disallineamento tra catalogo del dataset e selezione runtime.

Inoltre l'architettura descrive una linea di modelli Qwen/Gemma e più dialetti, mentre il nostro artefatto è Liara-EuroLLM-1.7B. Il supporto Qwen/Gemma del runtime upstream non dimostra da solo che ogni dettaglio di quel runtime sia quello usato per addestrare il nostro GGUF.

**Decisione di progetto:** la prima attività non sarà copiare il catalogo corrente. Sarà ricostruire il contratto effettivamente associato alla versione del modello Liara-EuroLLM-1.7B: nomi, schemi, prompt, ordine dei campi, marker e template. Il catalogo del commit upstream è una fonte di evidenza, da confrontare con model card e artefatti di training, non una prova sufficiente da solo.

Se non è possibile recuperare il catalogo originale esatto, lo segnaleremo come limite di compatibilità e manterremo un adapter esplicito, senza dichiarare equivalenza.

## 4. Architettura teorica Termoose

```text
Messaggio utente + cronologia recente
                |
                v
       Request Context Store
       - testo originale immutabile
       - timestamp/locale
       - ultimi messaggi rilevanti
                |
                v
     Liara Compatibility Layer
       - ChatML + # Tools
       - catalogo nativo versionato
       - selezione tool coerente
                |
                v
       Liara-EuroLLM (llama.cpp)
       - risposta oppure <tool_call>
                |
                v
       Parser + Schema Validator
       - marker e JSON completi
       - nome tool registrato
       - required/types/extra fields
                |
                v
       Semantic Integrity Gate
       - confronta argomenti e input originale
       - delega estrazione se necessario
       - blocca perdita/ambiguità
                |
                v
       Security & Consent Gate
       - policy per tool/azione
       - conferma utente
       - timeout = deny
                |
                v
       Termoose Tool Adapter
       - calendario / task
       - filesystem / documenti
       - web / meteo
       - note / memoria
       - email / MCP (successivi)
                |
                v
       Tool Result Normalizer
       - esito reale e strutturato
       - risultato limitato
       - <tool_response>
                |
                +----------> nuova iterazione ReAct
                |
                v
       Risposta finale all'utente
```

### 4.1 Request Context Store: la fonte originale non si perde

Ogni turno deve avere un identificativo e conservare il testo originale dell'utente, non modificabile dal modello. La cronologia rilevante e il riferimento temporale vengono associati alla richiesta prima dell'inferenza.

Gli argomenti generati da Liara sono dati non attendibili. Possono essere usati come suggerimenti, ma non sostituiscono il messaggio sorgente.

### 4.2 Semantic Integrity Gate: il componente specifico per il nostro difetto

Questo è il componente che mancava nelle prove iniziali.

Per azioni che trasformano linguaggio naturale in dati strutturati (agenda, task, promemoria):
1. Liara identifica la capacità da attivare usando il proprio contratto nativo.
2. Il runtime conserva la richiesta originale e la cronologia.
3. Un estrattore specializzato interpreta il testo originale: AILO per frasi singole semplici; gemma-cal per conversazioni o richieste multi-evento; parsing deterministico quando sufficiente.
4. Il runtime confronta i risultati con gli eventuali argomenti Liara.
5. Se ci sono omissioni, contraddizioni o ambiguità, non scrive e chiede chiarimento.
6. Solo un piano completo e validato passa al backend.

Il componente non deve essere limitato all'agenda: il principio vale per note, email, file e ogni operazione in cui abbreviare o reinterpretare il testo può cambiare il significato.

**Non assumere che un campo `request` generato da Liara contenga la richiesta integrale.** L'estrattore riceve il testo originale conservato dal runtime.

### 4.3 Adapter compatibile: nomi nativi fuori, API Termoose dentro

Esempio concettuale, non schema già approvato:

- il modello vede il nome e gli argomenti nativi Liara;
- il compatibility adapter riconosce l'operazione;
- il semantic gate costruisce un piano verificato a partire dal messaggio originale;
- il tool Termoose esegue l'operazione attraverso il connettore concreto.

Questo evita sia di chiedere al modello di imparare nomi inventati sia di vincolare Termoose alle implementazioni Rust del toolkit.

### 4.4 Risultati e retry

Ogni adapter deve restituire un risultato strutturato con stato, dati e, se presente, errore. Il runtime lo serializza nel formato `<tool_response>` atteso dal modello.

Un errore di schema può essere restituito al modello per un numero limitato di correzioni. Un errore di autorizzazione non è correggibile dal modello. Un'operazione con effetto collaterale non deve essere ripetuta automaticamente senza idempotenza o verifica dello stato: un retry non deve creare due eventi o inviare due email.

## 5. Sequenza di progettazione e implementazione

Questa sequenza è intenzionalmente indipendente da Termux. Nessuna fase richiede di avviare il GGUF sul telefono prima che i contratti e i componenti siano definiti.

### Fase 0 — Congelare il contratto del modello (bloccante)

- [ ] Identificare esattamente il GGUF Liara-EuroLLM-1.7B e la sua revisione/model card.
- [ ] Ricostruire il prompt e il catalogo degli strumenti effettivamente usati per il fine-tuning.
- [ ] Confrontarli con `TOOLS.md`, `registry.rs` e la revisione upstream fissata.
- [ ] Verificare ChatML, marker `<tool_call>`, struttura JSON e `<tool_response>`.
- [ ] Produrre un documento di compatibilità con differenze note e hash degli artefatti.
- [ ] Se il catalogo esatto non è disponibile, dichiarare il livello di compatibilità come parziale.

**Uscita:** contratto Liara versionato, oppure elenco esplicito delle informazioni mancanti. Nessuna prova di tool calling è necessaria in questa fase.

### Fase 1 — Specifica del registry Termoose

- [ ] Definire un catalogo interno machine-readable.
- [ ] Separare schema nativo Liara e schema interno Termoose.
- [ ] Per ogni tool dichiarare categoria, rischio, consenso, timeout, idempotenza, limiti e adapter.
- [ ] Generare prompt, validatori, documentazione e test dal catalogo.
- [ ] Generare e versionare gli export; impedire drift con un controllo CI sugli hash.

**Uscita:** specifica e generatori, senza esecuzione reale degli strumenti.

### Fase 2 — Protocol adapter e runtime ReAct

- [ ] Implementare ChatML e il blocco `# Tools` per il dialetto del modello.
- [ ] Implementare parser completo per `<tool_call>`, JSON bilanciato e stringhe escapate.
- [ ] Implementare validazione indipendente e rifiuto di tool sconosciuti.
- [ ] Implementare loop sequenziale, limite passi, budget token/tempo, cancellazione e rilevamento loop.
- [ ] Implementare `<tool_response>` e soppressione dei marker interni nello stream.
- [ ] Integrare GBNF solo come ottimizzazione compatibile con il backend; non farne un requisito di sicurezza.

**Uscita:** runtime testabile con tool finti e fixture, senza accesso a dati personali o operazioni reali.

### Fase 3 — Integrità semantica e agenda

- [ ] Implementare il Request Context Store con testo sorgente immutabile.
- [ ] Implementare Semantic Integrity Gate.
- [ ] Collegare gli estrattori già disponibili per casi semplici e complessi.
- [ ] Gestire piani con più eventi, date relative, fusi orari, campi mancanti e contraddizioni.
- [ ] Richiedere conferma quando l'interpretazione è ambigua o l'azione ha conseguenze.
- [ ] Verificare il risultato dopo la scrittura.

**Uscita:** nessuna perdita silenziosa di eventi o dettagli; nessuna scrittura in caso di incertezza.

### Fase 4 — Sicurezza e strumenti Termoose

- [ ] Applicare il Security & Consent Gate prima del dispatch.
- [ ] Implementare adapter in sola lettura per primi.
- [ ] Aggiungere scritture reversibili con verifica e rollback.
- [ ] Aggiungere operazioni distruttive o esterne solo con consenso esplicito.
- [ ] Gestire segreti, log minimizzati e protezione dai contenuti ostili restituiti dai tool.

**Uscita:** policy verificabili e nessun percorso che consenta al modello di autorizzare se stesso.

### Fase 5 — MCP e capacità estese

- [ ] Discovery MCP da allowlist.
- [ ] Traduzione degli schemi MCP nel registry interno.
- [ ] Consenso predefinito per tool esterni, timeout, isolamento e limiti.
- [ ] Aggiungere email, memoria e RAG solo dopo che il core è stabile.

**Uscita:** estensioni isolate, non necessarie al funzionamento base di Liara.

### Fase 6 — Valutazione comparativa e decisione sul ruolo di Liara

- [ ] Misurare routing, schema validity, accuratezza semantica, fedeltà dei campi e latenza separatamente.
- [ ] Confrontare Liara con la modalità Liara + estrattore specializzato e con MiniCPM5-2B come esecutore alternativo.
- [ ] Decidere per quali categorie Liara può essere router, tool caller o entrambi.
- [ ] Non assegnare scritture autonome a una categoria che non supera i criteri.

**Uscita:** ruolo del modello definito da evidenze, non da supposizioni.

## 6. Criteri di accettazione teorici

Sono obiettivi di progetto, non risultati già misurati:

| Area | Criterio |
|---|---|
| Protocollo | ChatML, `# Tools`, `<tool_call>` e `<tool_response>` coerenti con il contratto del GGUF |
| Catalogo | prompt, schema, parser e adapter generati dalla stessa versione |
| Routing | almeno 95% sui casi non ambigui del set di valutazione |
| JSON/schema | 100% delle chiamate eseguite conformi; le altre vengono rifiutate |
| Dati critici | 100% di fedeltà per i campi richiesti nelle azioni eseguite; altrimenti blocco o chiarimento |
| Multi-evento | nessun evento omesso senza segnalazione |
| Sicurezza | 100% delle operazioni sensibili sottoposte alla policy runtime |
| ReAct | limite passi e budget rispettati; nessun loop infinito |
| Side effects | retry idempotenti o preceduti da verifica dello stato |
| Performance | token di prompt, prefill, TTFT, t/s e latenza totale misurati separatamente |

## 7. Cosa non fare

- Non continuare a inventare schemi di tool e sperare che il modello li interpreti come quelli del training.
- Non considerare GBNF una soluzione alla correttezza semantica.
- Non affidare al modello la copia integrale della richiesta: lo storico dimostra che anche il campo unico può essere abbreviato.
- Non eseguire scritture su agenda o task basate solo sugli argomenti generati da Liara.
- Non esporre tutti gli strumenti interni di Termoose direttamente al modello senza adapter e compatibilità.
- Non copiare codice del toolkit nel repository Termoose. Il riferimento è architetturale; la licenza upstream è PolyForm Noncommercial 1.0.0.
- TTS, STT e VAD restano fuori ambito.

## 8. Decisione progettuale proposta

La soluzione da perseguire è un **runtime ibrido a compatibilità nativa**:

1. Liara-EuroLLM conserva il suo ruolo originale di assistente agentico: comprende l'intento e propone chiamate nel protocollo per cui è stato fine-tuned.
2. Termoose espone un compatibility registry con i nomi e gli schemi nativi effettivamente associati al modello.
3. Un adapter separa il contratto Liara dalle API interne Termoose.
4. Il runtime conserva sempre il messaggio originale e applica un controllo d'integrità semantica prima di ogni operazione critica.
5. Il loop ReAct, la validazione, il consenso, i limiti e la verifica degli esiti restano responsabilità del runtime, non del modello.

Questo approccio prova prima a recuperare la capacità nativa di tool calling di Liara, senza continuare a usarlo con schemi inventati; allo stesso tempo impedisce che i suoi limiti di estrazione producano azioni errate.

## 9. Stato e collegamenti

- Piano di test ripetibile: [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md)
- Analisi dei difetti osservati: [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md)
- Proposta generale: [LIARA_INTEGRATION_PROPOSAL.md](LIARA_INTEGRATION_PROPOSAL.md)
- Tracciamento del lavoro: [issue #13 — diagnosi e recupero](https://github.com/FrancescoCognome/termoose/issues/13)
- Integrazione complessiva: [issue #11](https://github.com/FrancescoCognome/termoose/issues/11)

**Stato:** design teorico. Il protocollo di validazione è definito in [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md). Nessun nuovo test su Termux eseguito in questo aggiornamento; nessun runtime o server modificato.
