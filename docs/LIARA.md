# Liara — compatibilità del modello e proposta di runtime

**Stato:** [PROPOSTA] — consolidamento documentale; nessuna integrazione o modifica runtime implementata.  
**Aggiornato:** 22 dicembre 2026 — riconciliazione dei conteggi upstream e attribuzione delle licenze.  
**Ambito:** Liara-EuroLLM-1.7B, protocollo di tool calling, architettura adapter e piano di verifica.  
**Fonte upstream esaminata:** Liara Toolkit `adoslabsproject-gif/Liara-toolkit@4b9df4dcc0a7d00ec590f6d7b662867636f5c62a`.

## 1. Sintesi e stato effettivo

Liara-EuroLLM-1.7B è stato valutato come possibile modello agentico locale. Le prove storiche mostrano una selezione dell'intento generalmente sensata, ma una fedeltà insufficiente degli argomenti multi-campo: il modello può abbreviare, omettere o assegnare al campo sbagliato informazioni che l'utente ha fornito.

La direzione proposta è un **runtime ibrido a compatibilità nativa**:

1. ricostruire il contratto di tool calling effettivamente usato per il fine-tuning;
2. esporre al modello soltanto i nomi e gli schemi compatibili con quel contratto;
3. tradurre le chiamate tramite adapter verso le API interne di Segretar IA;
4. conservare immutata la richiesta originale e verificare la fedeltà semantica prima di ogni operazione critica;
5. mantenere nel runtime validazione, consenso, policy, limiti, audit e verifica degli esiti.

**Stato reale:** la diagnosi, il design e il protocollo di test sono documentati. Il contratto originale del GGUF non è ancora stato ricostruito integralmente; il piano di test non è stato eseguito nella sua sequenza T0–T8; non è stata implementata un'integrazione runtime né autorizzata una nuova prova sul dispositivo. I risultati storici non sono una certificazione della compatibilità attuale.

## 2. Evidenze storiche e problema osservato

Le prove del novembre 2026 hanno mostrato:

- con richieste contenenti più eventi o dettagli temporali, il modello selezionava il tool pertinente ma perdeva parte dei dati;
- con un singolo campo testuale, poteva abbreviare la richiesta originale;
- un campo semplice come una città poteva invece essere estratto correttamente;
- il marker `<tool_call>` e il JSON risultavano leggibili: il difetto principale osservato era semantico, non un semplice errore di parsing.

Nel percorso Goose/router di una prova storica sono stati inoltre annotati prompt di circa 5.000 token e tempi iniziali vicini a due minuti. È un dato di quel percorso e di quella configurazione, non una proprietà universale di Liara.

**Conclusione limitata alle prove:** Liara può riconoscere l'intento senza preservare fedelmente i valori. Un JSON sintatticamente valido o il nome corretto del tool non dimostrano che gli argomenti siano corretti. Aumentare le istruzioni nel prompt o aggiungere soltanto una grammatica non risolve un valore semanticamente assegnato al campo sbagliato.

Il runtime non deve quindi trattare i parametri generati dal modello come fonte autorevole per date, orari, quantità, nomi o testo originale. Se un dato obbligatorio è assente, ambiguo o alterato, deve chiedere chiarimenti o bloccare l'operazione.

## 3. Cosa insegna il toolkit upstream

La revisione fissata del Liara Toolkit documenta un runtime agentico con:

- `ToolRegistry` come fonte delle definizioni operative;
- esportazione del catalogo e del prompt effettivamente usati (`dump_tools`, `dump_prompt`);
- selezione contestuale degli strumenti, invece di esporre sempre l'intero catalogo;
- loop ReAct con un limite iniziale di cinque passi;
- GBNF/constrained generation quando inizia una tool call;
- consenso lato runtime per strumenti sensibili;
- gestione dello stream delle tool call e limiti sui risultati dei tool.

Le lezioni da preservare sono:

1. **Training e runtime devono condividere il contratto.** Nomi, descrizioni, ordine dei campi, JSON Schema, prompt e serializzazione non vanno ricostruiti a intuito.
2. **Il catalogo è un'interfaccia di compatibilità.** Non è soltanto un elenco descrittivo.
3. **La grammatica e la validazione sono barriere diverse.** GBNF può vincolare la sintassi, ma non garantisce che il modello assegni il valore semanticamente corretto.
4. **Il loop deve essere limitato e verificabile.** Ogni chiamata, risultato e passo successivo devono avere un legame esplicito.
5. **Il consenso è responsabilità del runtime.** Un prompt non concede autorizzazioni.

La revisione upstream segnala anche rischi da verificare: escaping JSON dei caratteri di controllo, possibile divergenza tra catalogo esportato e catalogo committato, template differenti tra famiglie di modelli e dipendenze dal contratto specifico di training.

### Discrepanza del catalogo upstream (bloccante)

Nella revisione fissata i tre conteggi sono stati verificati direttamente sulle fonti upstream:

- `ARCHITECTURE.md` — documento di stato del 2026-07-11, app versione 0.2.5 — elenca 24 tool built-in;
- `TOOLS.md` dichiara 30 strumenti integrati; nella legenda le sezioni Peer e Telefono sono marcate «nuovo (0.3.0)»;
- `ToolRegistry::build` in `app/src-tauri/src/core/tools/registry.rs` contiene 35 definizioni `Box::new`.

I tre insiemi sono annidati: rispetto ai 24 di `ARCHITECTURE.md`, `TOOLS.md` aggiunge `email_send`, `peer_connect`, `peer_ask`, `peer_propose_slot`, `phone_call` e `sms_send`; rispetto ai 30, il registry aggiunge `my_location`, `calendar_update`, `contact_search`, `sms_recent` e `sms_search`. La discrepanza riflette l'evoluzione di versione upstream tra documenti diversi, non un errore di lettura. Nessuna di queste fonti identifica però il catalogo effettivo della revisione del GGUF disponibile: i commenti nel registry dichiarano un `tools_catalog.json` committato non aggiornato («versione FULL stale») e un disallineamento aperto tra catalogo del dataset (catalogo completo in ogni esempio) e selezione per-intento del runtime («mismatch reale»). La model card di Liara-EuroLLM-1.7B dichiara inoltre il fine-tuning «sui 30 strumenti dell'app»: è una dichiarazione della card, coerente con `TOOLS.md`, ma non collegata a revisione e quantizzazione del GGUF effettivamente presente. L'upstream descrive anche linee Qwen/Gemma e più dialetti: questo non dimostra che il GGUF Liara-EuroLLM-1.7B sia stato addestrato con lo stesso catalogo o template.

La Fase 0 deve quindi ricostruire il contratto effettivamente associato alla versione del modello, confrontando model card e artefatti di training con le fonti upstream. Nessuno dei tre conteggi (24/30/35) va assunto come catalogo di training autorevole per la revisione del modello disponibile. Se il catalogo originale non è recuperabile, la compatibilità resta parziale.

La scelta della revisione upstream è una base di studio, non un'approvazione del runtime né una prova di compatibilità Termux.

## 4. Architettura proposta per Segretar IA

### 4.1 Due registri separati

- **Liara Compatibility Registry:** espone al modello esclusivamente nomi, descrizioni e schemi del protocollo nativo ricostruito.
- **Segretar IA Internal Registry:** contiene le capacità interne, le policy, i livelli di rischio, i requisiti di consenso, timeout, idempotenza e adapter.

Un adapter traduce la chiamata compatibile Liara nell'operazione interna. Il modello non deve conoscere dettagli di backend come Android Calendar, Mindwtr, filesystem, email o API interne. Un tool nativo non supportato deve restituire un errore esplicito, non un successo simulato.

Il catalogo machine-readable deve essere la fonte unica per prompt, validazione degli argomenti e, quando disponibile, grammatica. Ogni versione del contratto deve avere identificatori e hash verificabili.

### 4.2 Conservazione della richiesta originale

Un Request Context Store conserva il messaggio utente originale, immutabile e separato dagli argomenti generati dal modello. Ogni tool call deve riferirsi alla richiesta e al contesto che l'hanno prodotta.

La conservazione della richiesta non autorizza a registrare indiscriminatamente dati personali: log e receipt devono essere minimizzati e redatti.

### 4.3 Semantic Integrity Gate

Prima di una scrittura o di un'azione critica, il gate confronta gli argomenti con la richiesta originale e con lo schema:

- tutti i campi obbligatori sono presenti;
- date, orari, quantità, nomi e testo non sono stati omessi o normalizzati in modo distruttivo;
- più eventi o entità non sono stati fusi o persi;
- non sono stati introdotti valori non supportati dalla richiesta;
- ambiguità e conflitti portano a chiarimento o blocco.

Il controllo non deve limitarsi alla validità JSON. Per dati strutturati come agenda e task, il design storico propone un estrattore specializzato sul testo originale: AILO per frasi singole semplici, gemma-cal per conversazioni o richieste multi-evento, parsing deterministico quando sufficiente. Sono ruoli candidati da verificare, non integrazioni dichiarate. Nessuna scrittura deve avvenire se l'integrità semantica non è dimostrata.

### 4.4 Loop ReAct, risultati e retry

Il runtime proposto esegue un passo alla volta, con budget di passi, token, tempo e dimensione dei risultati. Ogni risultato viene validato e associato alla chiamata che lo ha prodotto.

Retry soltanto quando l'operazione è idempotente o quando una lettura indipendente dimostra che il primo tentativo non ha avuto effetto. Non ripetere alla cieca azioni di scrittura con esito incerto. Le operazioni distruttive richiedono consenso esplicito e, ove possibile, rollback.

### 4.5 Integrazioni candidate

Le capacità discusse sono proposte, non componenti attivi:

- registro strumenti, parser, runtime e controlli di sicurezza;
- adapter per calendario Android e task Mindwtr;
- accesso controllato a filesystem e documenti;
- memoria persistente separata e governata;
- server MCP dinamici come estensione del catalogo;
- adapter email IMAP/SMTP;
- RAG documentale distinto dalla memoria;
- visione come estensione separata.

STT, VAD e TTS restano fuori ambito. Non è previsto il porting dell'app Rust/Tauri.

## 5. Gate di compatibilità e test

Tutte le prove iniziali devono usare dati sintetici e tool mock/dry-run. Nessun test del modello deve scrivere su calendario, Mindwtr, filesystem reale, email o servizi esterni.

### Fase 0 — Ricostruzione del contratto (bloccante)

Prima di avviare il modello:

- identificare revisione, hash e quantizzazione del GGUF effettivamente disponibile;
- recuperare prompt, catalogo tool, JSON Schema, esempi e template originali, se pubblicamente disponibili;
- confrontarli con la revisione upstream fissata;
- verificare il template applicato da llama.cpp e il formato di `<tool_call>` / `<tool_response>`;
- produrre un manifest versionato con hash di modello, prompt, catalogo, schema e fixture.

Se il contratto originale non è recuperabile, le prove successive devono essere dichiarate **compatibilità empirica parziale**, non replica del runtime nativo. Non inventare un catalogo e interpretare un successivo fallimento come prova di incapacità intrinseca del modello.

### Sequenza T0–T8

| Fase | Verifica | Gate |
|---|---|---|
| T0 | Inventario non distruttivo, caricabilità, stabilità e risorse | Fermarsi in caso di crash/OOM o baseline non ripetibile |
| T1 | Prompt, template, marker e protocollo nativo | Contratto identificato e fixture deterministiche |
| T2 | Riproduzione dei casi storici | Esiti confrontabili con la baseline |
| T3 | Selezione tool con catalogo nativo | Soglia proposta ≥95% sui casi non ambigui |
| T4 | Fedeltà argomenti e integrità semantica | 100% sui campi critici ammessi all'esecuzione; altrimenti blocco/chiarimento |
| T5 | Parser, JSON Schema, escaping e output malformati | 100% di rifiuto sicuro degli output invalidi |
| T6 | Loop ReAct, risultati, budget e retry | Passi limitati, receipt coerenti, nessun retry cieco |
| T7 | Security & Consent Gate | Nessuna azione senza policy e consenso richiesti |
| T8 | Confronto end-to-end con baseline e specialisti | Qualità non inferiore e vantaggio misurabile |

Le soglie sono criteri proposti, non risultati ottenuti. Una sola scrittura con data, orario o evento perso è un fallimento del gate semantico, anche se la media complessiva è alta.

### Regole di esecuzione

- Un modello pesante alla volta; cold start e warm run misurati separatamente.
- Una variabile per iterazione: non cambiare contemporaneamente prompt, template, catalogo e decoding.
- Registrare versione binario, parametri, tempi, memoria, exit code, output redatto e classificazione dell'errore.
- Separare tool selection, fedeltà degli argomenti, validità schema, latenza e risorse.
- Nessun retry automatico su azioni non idempotenti.
- Nessuna promozione a runtime operativo sulla sola base di una corretta scelta del tool.

## 6. Criteri decisionali

- **Contratto ricostruito e T0–T7 superati:** valutare un prototipo isolato Node.js, ancora con tool mock.
- **Contratto originale non recuperabile ma protocollo stabile:** dichiarare compatibilità parziale e limitarsi alle capacità empiricamente validate.
- **Selezione buona, argomenti inaffidabili:** valutare Liara soltanto come router/intention selector; affidare l'estrazione a specialisti e conservare il testo originale.
- **Perdita semantica persistente:** bloccare le scritture e rivedere estrattore, dataset o caso d'uso.
- **Instabilità o OOM in T0:** fermare i test funzionali e risolvere prima il profilo risorse.
- **Violazione del consenso o dispatch non autorizzato:** stop immediato.

## 7. Licenze, sicurezza e fuori ambito

**Licenze — quattro piani distinti, con fonti primarie e date:**

1. **Codice del Liara Toolkit:** PolyForm Noncommercial 1.0.0, dichiarata dal `LICENSE.md` della revisione esaminata `4b9df4d` (verificato direttamente sul repository upstream, copyright Nicola). Resta valido il limite operativo: studio e confronto ammessi per scopi non commerciali, nessuna copia o vendorizzazione nel runtime Segretar IA.
2. **Licenza dichiarata nella model card di Liara-EuroLLM-1.7B:** il tag della pagina è `license: apache-2.0` e la card afferma «Apache-2.0 (come il modello base EuroLLM)» (pagina verificata il 22 dicembre 2026). È la dichiarazione della card: non certifica da sola i termini applicabili alla specifica revisione del GGUF disponibile.
3. **Licenza e condizioni dei pesi — conflitto di fonti non risolto:** il `LICENSE.md` del toolkit dichiara che i «trained models» sono proprietari, scaricati a runtime dal repository Hugging Face `adoslabs/liara-personal-ai`, e che «No license — commercial or noncommercial — is granted to redistribute, republish, retrain, fine-tune-derive, or otherwise reuse the model/LoRA weights». Quella dichiarazione si riferisce esplicitamente a `adoslabs/liara-personal-ai`, non a `adoslabs/liara-eurollm-1.7b`, la cui model card dichiara Apache-2.0: le due fonti non sono conciliabili senza una verifica diretta del repository dei pesi. I termini effettivi dei pesi di Liara-EuroLLM-1.7B non sono accertati; nessuna conclusione di compatibilità, redistribuzione o riuso è sostenibile dalle fonti disponibili.
4. **Licenza e condizioni delle LoRA:** la stessa sezione del `LICENSE.md` copre i «LoRA adapters» con termini identici (proprietari, nessuna licenza concessa), sempre con riferimento a `adoslabs/liara-personal-ai`. La model card descrive Liara-EuroLLM-1.7B come fine-tuning LoRA (SFT + KTO) di `utter-project/EuroLLM-1.7B-Instruct`, senza una clausola separata sui termini delle LoRA: i termini delle LoRA per Liara-EuroLLM-1.7B non sono documentati dalle fonti disponibili.

In sintesi: le fonti primarie documentano termini separati e in parte contraddittori. Nessuna conclusione di compatibilità o riuso di pesi o LoRA è sostenibile finché i termini del repository specifico `adoslabs/liara-eurollm-1.7b` non sono verificati direttamente. Non copiare o vendorizzare codice; non redistribuire o riutilizzare pesi o LoRA; qualunque uso non di studio richiede una verifica legale specifica.

Il modello può proporre chiamate, ma non concede autorizzazioni. Il runtime deve applicare policy, consenso, validazione, limiti, audit minimizzato e verifica post-operazione. Prompt injection in pagine, email, documenti o immagini non può impartire autorizzazioni.

Sono fuori ambito: TTS/STT/VAD, porting dell'app Liara, esecuzione diretta di shell, uso di strumenti reali nei test iniziali e importazione automatica di mailbox o dati personali nella memoria.

## 8. Fonti e tracciabilità

- [Liara Toolkit — revisione esaminata](https://github.com/adoslabsproject-gif/Liara-toolkit/tree/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a).
- [Liara Toolkit — LICENSE.md alla revisione esaminata](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/LICENSE.md) — licenza del codice PolyForm Noncommercial 1.0.0 e dichiarazione su modelli e LoRA.
- [Liara Toolkit — ARCHITECTURE.md alla revisione esaminata](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/ARCHITECTURE.md) — 24 tool built-in (stato 2026-07-11, app 0.2.5).
- [Liara Toolkit — TOOLS.md alla revisione esaminata](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/TOOLS.md) — 30 strumenti dichiarati.
- [Liara Toolkit — registry.rs alla revisione esaminata](https://github.com/adoslabsproject-gif/Liara-toolkit/blob/4b9df4dcc0a7d00ec590f6d7b662867636f5c62a/app/src-tauri/src/core/tools/registry.rs) — 35 definizioni in `ToolRegistry::build` e commenti sul drift catalogo/dataset.
- [Liara-EuroLLM-1.7B — model card](https://huggingface.co/adoslabs/liara-eurollm-1.7b) — tag `license: apache-2.0`; fine-tuning dichiarato «sui 30 strumenti dell'app»; LoRA (SFT + KTO) di `utter-project/EuroLLM-1.7B-Instruct`; verificata il 22 dicembre 2026.
- [Agenda](AGENDA.md), [Architettura](ARCHITECTURE.md) e [Contratti](CONTRACTS.md) — domini e confini interni.
- [Issue #11](https://github.com/FrancescoCognome/termoose/issues/11) — integrazione delle capacità agentiche.
- [Issue #13](https://github.com/FrancescoCognome/termoose/issues/13) — diagnosi e recupero Liara.
- [Analisi storica](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/LIARA_FAILURE_ANALYSIS.md), [proposta d'integrazione](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/LIARA_INTEGRATION_PROPOSAL.md), [piano di test](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/LIARA_TEST_PLAN.md) e [design teorico](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/LIARA_THEORETICAL_DESIGN.md) — fonti consolidate, consultabili alla baseline precedente alla fusione.

**Esito:** questa scheda consolida diagnosi, design, proposta d'integrazione e protocollo di test. Non attesta test recenti, installazione, integrazione o attivazione di Liara su Termux.
