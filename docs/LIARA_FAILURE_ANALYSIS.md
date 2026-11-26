# Analisi dei problemi di Liara-EuroLLM-1.7B e piano di recupero

**Stato:** [ANALISI / PROPOSTA] — nessuna modifica al runtime Termux; nessun fix dichiarato implementato  
**Data:** 26 novembre 2026  
**Modello provato:** Liara-EuroLLM-1.7B Q8_0, llama.cpp, endpoint locale 8091  
**Riferimenti:** [Liara Toolkit](https://github.com/adoslabsproject-gif/Liara-toolkit/tree/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a), [architettura upstream](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/ARCHITECTURE.md), [registro upstream](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/tools/registry.rs), [loop upstream](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/agent/agent_loop.rs).

Questa analisi ricostruisce i problemi osservati nelle prove Termux e li confronta con il codice upstream. È il documento diagnostico iniziale; la progettazione teorica completa, che precede intenzionalmente qualsiasi nuovo test sul telefono, è in [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md). Non propone di copiare l'app Rust/Tauri: il target resta un adapter/runtime Node.js di Termoose.

## 1. Evidenze storiche: cosa non funzionava

### 1.1 Il modello sceglieva l'intento, ma alterava gli argomenti

Nella prova documentata con `test-liara3.sh` (16 novembre 2026), il server era avviato con Liara-EuroLLM-1.7B Q8_0, contesto 4096 e template ChatML. Il prompt esponeva tre tool di prova:

- `aggiungi_agenda(richiesta)`
- `crea_nota(testo)`
- `meteo(citta)`

Risultati osservati:

- 4/4 decisioni di routing erano sensate: agenda, nota/agenda, meteo e risposta senza tool.
- Su «giovedì alle 18 la palestra e venerdì alle 20:30 la cena dai nonni», Liara ha chiamato `aggiungi_agenda` ma ha restituito soltanto `richiesta: "palestra"`: ha perso giorno, orario e secondo impegno.
- Su «Ricordami di comprare il latte», ha abbreviato il valore in «comprare latte».
- Il campo semplice `citta: "Milano"` è stato invece estratto correttamente.

La conclusione supportata dalla prova non è che il modello non sappia fare tool calling: sa selezionare il tool, ma non è affidabile nel preservare contenuti complessi nei parametri. Il problema è particolarmente grave quando un campo contiene più eventi o dettagli temporali.

### 1.2 Il problema non si risolve aggiungendo istruzioni al prompt

La prova storica mostra che Liara riassume/normalizza il testo invece di copiarlo fedelmente. Perciò il runtime non deve trattare i parametri generati dal modello come fonte autorevole per date, orari, quantità, nomi o testo originale. Aumentare la verbosità del prompt potrebbe anche peggiorare il costo di prefill sul telefono.

### 1.3 Contesto e latenza nel percorso Goose

Le prove successive del router Goose hanno registrato richieste ai subagenti con circa 5.000 token di istruzioni e strumenti e una prima elaborazione vicina a due minuti. Nello stesso riepilogo è annotato che Liara (1,7B) sbagliava i valori dei campi quando gli strumenti avevano più parametri.

Questo dato riguarda il prompt del percorso Goose/router di quella prova, non dimostra che ogni prompt Liara debba essere di 5.000 token. Va misurato separatamente. La riduzione del catalogo esposto e delle istruzioni ripetute è comunque una linea di lavoro concreta.

### 1.4 Ruolo attuale del modello

La memoria tecnica del 19 novembre registra Liara sulla porta 8091, Q8_0, con formato `tool_call` corretto ma argomenti multi-campo errati; l'uso era quindi stato declassato a router/chat. L'agenda riportava ancora Liara come limitata.

## 2. Cosa chiarisce il repository upstream

Il repository upstream non è solo una demo di prompt. La revisione esaminata documenta un runtime agentico con:

- `ToolRegistry` come fonte del catalogo e del rendering del blocco strumenti;
- esportazione del catalogo tramite `dump_tools` / `tools_catalog.json`, usata anche per il dataset di fine-tuning («training == runtime»);
- selezione contestuale degli strumenti, invece di esporre sempre tutto;
- loop ReAct fino a cinque passi;
- GBNF applicata quando inizia una chiamata `<tool_call>`;
- consenso lato runtime per strumenti sensibili;
- tool-forcing e intent guards per casi in cui un modello piccolo tende a descrivere una chiamata senza eseguirla;
- soppressione dello stream JSON delle tool call dalla risposta mostrata all'utente;
- cap dei risultati dei tool per contenere il contesto.

Il codice upstream evidenzia anche problemi reali che vanno trattati come lezioni, non come garanzia che il modello li risolva automaticamente:

1. Nel registro è documentato un bug critico: newline/control character grezzi dentro stringhe JSON (ad esempio body email, note o scritture multi-riga) facevano fallire il parsing; la correzione impone escaping JSON corretto.
2. Il commento del registro segnala un possibile drift: il `tools_catalog.json` committato può essere una versione FULL obsoleta rispetto al rendering compatto generato dal codice. L'export deve quindi essere rigenerato e verificato, non assunto corretto solo perché esiste.
3. Il runtime distingue dialetti di prompt differenti (Qwen ChatML e Gemma); non è corretto riutilizzare indiscriminatamente il template di un'altra famiglia.
4. La GBNF rende il JSON sintatticamente valido, ma non garantisce che il modello assegni il valore semanticamente corretto al campo giusto.

Il repository upstream costituisce un riferimento comportamentale e architetturale. Il suo codice è Rust/Tauri e la licenza del toolkit è PolyForm Noncommercial 1.0.0: non copiare o vendorizzare codice nel runtime Termoose senza una revisione legale separata.

## 3. Ipotesi da verificare, non ancora conclusioni

- **Mismatch del contratto di training:** il test iniziale usava tre tool inventati per l'esperimento. Non è dimostrato che nomi, descrizioni, schema e prompt coincidessero con quelli usati per addestrare Liara. La model card dichiara il fine-tuning per il dominio Liara; il repository ora permette di ispezionare il catalogo reale, ma va ancora verificata la corrispondenza esatta con la revisione del modello scaricato.
- **Template e token:** il test usava `--chat-template chatml`; va verificato il template effettivo del GGUF e il protocollo atteso, non assumere che la sola presenza di ChatML basti.
- **Effetto della dimensione del catalogo:** non è ancora misurato quanto la selezione contestuale e la compattezza del prompt migliorino latenza e accuratezza sul telefono.
- **Limite intrinseco del modello:** anche con schema e prompt allineati, il modello 1,7B potrebbe continuare a perdere dettagli multi-campo. Serve una valutazione quantitativa prima di assegnargli operazioni con effetti reali.

## 4. Strategia di risoluzione proposta

### Fase A — Congelare e riprodurre la baseline

- Recuperare gli script storici `test-liara.sh`, `test-liara2.sh`, `test-liara3.sh` e, se ancora disponibili sul dispositivo, i relativi log; non ricostruire output mancanti a memoria.
- Registrare hash del GGUF, versione/commit llama.cpp, comando di avvio, template, contesto, sampling, endpoint e prompt esatto.
- Creare un set di fixture sintetiche e deterministiche: richiesta semplice, singolo evento, più eventi, data relativa, promemoria, meteo, nessun tool, parametri mancanti/extra e stringhe con newline/virgolette.
- Misurare separatamente: scelta tool, validità JSON, correttezza semantica dei campi, fedeltà del testo, token di prompt/prefill, tempo al primo token e tempo totale.

**Gate A:** baseline ripetibile, senza dati personali, con output grezzi salvati come fixture.

### Fase B — Allineare il contratto Liara

- Estrarre dalla revisione upstream il catalogo effettivo e il modo in cui viene renderizzato; identificare gli strumenti e i campi pertinenti ai casi Termoose.
- Confrontare catalogo, descrizioni, nomi e schema con il prompt del test storico e con la model card/dataset disponibile.
- Costruire un adapter compatibile che preservi `# Tools`, ChatML e `<tool_call>{"name":"…","arguments":{…}}</tool_call>`, con `<tool_response>` nel formato atteso.
- Non presumere che il catalogo completo upstream debba essere esposto in ogni richiesta: applicare una selezione contestuale deterministica e verificabile.
- Generare prompt e validatori da una singola definizione di tool; non mantenere copie manuali divergenti.

**Gate B:** fixture di protocollo passano e il prompt effettivo è tracciabile alla definizione versionata del catalogo.

### Fase C — Separare routing e interpretazione dei dati

Principio centrale: **Liara può decidere quale capacità attivare, ma non deve riscrivere il dato sorgente.**

- Conservare il messaggio utente originale fuori dai parametri generati dal modello.
- Per agenda e task, passare il testo originale all'estrattore specializzato già disponibile (AILO per frasi semplici; gemma-cal per casi conversazionali/complessi), oppure a un parser deterministico dove possibile.
- Trattare i parametri Liara come suggerimenti non attendibili: validare schema, completezza e coerenza; non usarli per sovrascrivere o abbreviare il testo originale.
- Per strumenti che richiedono un singolo dato semplice (es. città), accettare il valore solo dopo validazione; in caso di ambiguità chiedere chiarimento.
- Non eseguire scritture in agenda basate su una tool call che abbia perso o alterato parti della richiesta.

**Gate C:** nessun dettaglio presente nell'input originale può scomparire silenziosamente nel percorso di creazione; i casi ambigui si fermano o vengono delegati.

### Fase D — Hardening del parser e del loop

- Parser a stati per delimitare la tool call; rifiutare tool sconosciuti, JSON troncato, argomenti non conformi e payload fuori limite.
- Gestire escaping di newline, virgolette, backslash e caratteri di controllo; test anti-regressione specifici.
- Usare GBNF/constrained decoding solo se il backend e il formato effettivo lo supportano; mantenere sempre validazione indipendente lato Node.js.
- Loop ReAct limitato e configurabile, con timeout, budget token, rilevamento ripetizioni, errori adapter e arresto sicuro.
- Restituire tool result strutturati e limitati; non confondere testo dell'assistente che menziona un tool con una vera chiamata.
- Security/consent gate applicato dal runtime prima dell'esecuzione; il modello non può autorizzare se stesso.

**Gate D:** suite parser/loop e test di consenso superati; nessuna azione eseguita su chiamata malformata o non autorizzata.

### Fase E — Decisione sul ruolo del modello

Dopo A-D, confrontare tre modalità sullo stesso dataset:

1. Liara come router/intent selector, con parametri ignorati o ridotti al minimo.
2. Liara come tool caller completo, solo per gli schemi per cui supera le soglie di accuratezza.
3. Modello alternativo (es. MiniCPM5-2B) per il tool calling agentico, mantenendo Liara come router leggero.

La scelta deve dipendere dai risultati e dal costo sul dispositivo, non dalla sola compatibilità dichiarata.

## 5. Soglie iniziali proposte

Da confermare dopo la baseline:

- Tool selection: almeno 95% sui casi non ambigui.
- Validità schema: 100% dopo validazione runtime (gli output invalidi vengono rifiutati, non corretti alla cieca).
- Fedeltà dei campi critici (date, orari, quantità, nomi, testo originale): 100% nei casi ammessi all'esecuzione; altrimenti fallback/clarification.
- Nessuna scrittura agenda se il parser perde un evento o un dettaglio obbligatorio.
- Prompt e tempi misurati separatamente per Liara standalone e Goose subagent; niente regressione non spiegata rispetto alla baseline.

Queste soglie sono criteri di sicurezza proposti, non risultati già ottenuti.

## 6. Fuori ambito

- TTS, STT e VAD.
- Portare l'app desktop/mobile Liara in Termoose.
- Copiare codice upstream o i suoi pesi nel repository.
- Consentire al modello di eseguire direttamente shell o operazioni distruttive.
- Dichiarare risolto il problema sulla sola base di JSON valido o di una corretta scelta del nome tool.

## 7. Dipendenze e collegamenti

- [Piano di test Liara-EuroLLM-1.7B](LIARA_TEST_PLAN.md)
- [Proposta generale di integrazione Liara](LIARA_INTEGRATION_PROPOSAL.md)
- [Issue #11 — integrazione delle capacità agentiche Liara](https://github.com/FrancescoCognome/termoose/issues/11)
- **Kai + Goose — Parte 2** e **Memoria Claude.txt** — materiali storici caricati nella conversazione; non vengono copiati nel repository.
- [Liara Toolkit, revisione esaminata](https://github.com/adoslabsproject-gif/Liara-toolkit/tree/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a)

## 8. Stato

Questo documento è un piano di indagine e risoluzione. Il protocollo ripetibile è in [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md). Non certifica la compatibilità end-to-end, non modifica il router o i server llama.cpp su Termux e non dichiara risolto alcun difetto.
