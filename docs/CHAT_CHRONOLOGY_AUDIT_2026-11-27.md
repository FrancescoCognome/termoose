# Audit cronologico e tracciabilità delle decisioni — 27 novembre 2026

## Scopo e criterio

Questo documento trasforma le due esportazioni di chat in una cronologia operativa verificabile. Non è una trascrizione e non promuove automaticamente ogni proposta dell'assistente a decisione del progetto.

Classificazione:
- **DECISIONE UTENTE**: scelta o vincolo espresso direttamente dall'utente.
- **TEST CONFERMATO**: output osservato nella conversazione; vale per quella prova e quella configurazione.
- **STATO RIFERITO**: dichiarazione dell'utente o memoria a una data, non verifica live.
- **PROPOSTA**: suggerimento dell'assistente non esplicitamente accettato.
- **SUPERATO**: scelta o configurazione sostituita da una decisione/test successivo.
- **DA RICONCILIARE**: informazione che richiede confronto con file runtime, audit o sorgente più recente.

I riferimenti Parte 1:Lx-Ly e Parte 2:Lx-Ly sono numeri di riga delle esportazioni originali. Gli hash completi delle copie analizzate sono nel documento KNOWLEDGE_BASE_AUDIT_2026-11-26.md. Le esportazioni integrali restano fuori dal repository per privacy e dimensione.

## Cronologia ricostruita

| Periodo | Decisioni e fatti ricostruiti | Classe | Traccia primaria | Stato nel repository |
|---|---|---|---|---|
| 22 ottobre 2026 | Visione iniziale: assistente Kai su Android con interfaccia cloud; modelli locali on-demand in Termux per task specializzati; nessun modello pesante sempre residente. Ecosistema con routing, agenda, coding/shell e memoria progressiva. | DECISIONE UTENTE | Parte 1:L9-L406 | Coperto da VISION.md, ARCHITECTURE.md, DECISIONS.md; mantenere come origine storica, non come descrizione dell'implementazione attuale. |
| 22 ottobre 2026 | Confine privacy esplicito: Rizzo-PII non deve interporsi tra persona e interfaccia chat di Kai; può anonimizzare dati destinati a freebuff o ad altri servizi remoti. L'utente chiede anche un agente che automatizzi debugging e gestione dell'ecosistema, senza dover operare continuamente tra terminali. | DECISIONE UTENTE | Parte 1:L407-L485; L726-L795 | Vincolo privacy da conservare in ogni progetto di pipeline PII. Kai ↔ Termux/Mirage resta un obiettivo storico, non un'integrazione runtime verificata. |
| Fine ottobre–prima metà novembre (sequenza nella Parte 1) | Freebuff viene prima valutato come gateway, poi l'utente dichiara di non volerlo più usare in Goose. Vengono elencati provider disponibili: GroqCloud, NVIDIA, Mistral, OpenRouter con modelli free ZDR e Hugging Face. | DECISIONE UTENTE; SUPERATO | Parte 1:L1005-L1192 | Freebuff non va trattato come dipendenza installata o componente corrente. La sua valutazione resta nel registro storico. |
| Prima metà novembre 2026 | Goose viene installato in Termux. Si esplorano provider e modelli cloud; la preferenza iniziale per gpt-oss-20B/Kimi evolve verso Groq gpt-oss-120B come coordinatore per qualità/velocità, con successiva constatazione del limite TPM nel tool calling. | DECISIONE EVOLUTIVA | Parte 1:L1193-L1415; Parte 2:L1748-L1800 | La scelta corrente va letta con i successivi limiti Groq e con la configurazione attiva catturata il 26-11, non isolando il primo modello selezionato. |
| 15–16 novembre 2026 | Verifica llama.cpp su Termux e GPU Adreno 732: la conversazione mostra clinfo con piattaforma Qualcomm e test OpenCL. In seguito viene anche ricompilata/eseguita una build CPU-only; l'utente corregge esplicitamente l'assistente quando viene dato per scontato che la build corrente abbia OpenCL. | TEST CONFERMATO + DA RICONCILIARE | Parte 1:L5126-L5145; L6286-L6438; L10648-L12044 | La capacità OpenCL del dispositivo è confermata, ma non ogni binario llama.cpp successivo è automaticamente OpenCL-enabled. La cattura launcher del 26-11 è la fonte per i flag dei processi poi documentati. |
| 15–16 novembre 2026 | LLaMAntino viene scelto per report notturni in italiano; DeepSeek-R1-Distill-Llama-8B per ragionamento/debug differito. L'utente chiarisce che i modelli da 7–8B in su non sono per l'interazione diretta quotidiana. | DECISIONE UTENTE | Parte 1:L15118-L16456 | Ruoli e vincolo di latenza sono in MODELS.md; verificare sempre peso, quantizzazione, launcher e stato d'installazione separatamente. |
| 15–17 novembre 2026 | Prove coding: Spark-X2.6-4B mostra limiti di template/contesto e risultati non sufficienti. Il fine-tune MiniCPM5-2B-Claude-Fable5-1-Thinking-Agentic produce codice/azioni non affidabili; l'utente sceglie MiniCPM5-2B standard al suo posto. | TEST CONFERMATO; DECISIONE UTENTE; SUPERATO | Parte 1:L17920-L19616; L19536-L21629 | Il modello Fable5.1 non è la scelta approvata. MiniCPM5 base è il worker locale di coding nella baseline successiva. Non attribuire al solo test di generazione codice la validazione completa del tool calling. |
| 16–17 novembre 2026 | Gemma-Cal E4B Q4_K_M viene testato per estrazione agenda da chat. Il primo output raggiunge il limite; aumentando il budget, il test termina con finish_reason stop e due eventi corretti (palestra 19/11 18:00; cena 20/11 20:30). La prova CPU è lenta; il test GPU non offre un vantaggio chiaro nella prova breve, ma l'utente decide comunque di mantenere la GPU per il test funzionale e accetta latenze di diversi minuti. | TEST CONFERMATO; DECISIONE UTENTE | Parte 2:L350-L507 | AGENDA.md, MODELS.md e launcher catturato il 26-11 devono riflettere il test riuscito e la configurazione effettivamente usata, senza confondere velocità CPU/GPU. |
| 16–17 novembre 2026 | EuroLLM-1.7B-Instruct standard non segue adeguatamente le istruzioni nei test agenda/riscrittura. L'utente corregge il nome: il modello desiderato è Liara-EuroLLM-1.7B (adoslabs/liara-eurollm-1.7b). Liara seleziona correttamente gli strumenti semplici, ma sbaglia o tronca gli argomenti strutturati e riassume il testo originale. | TEST CONFERMATO; DECISIONE UTENTE; SUPERATO | Parte 2:L554-L586; L590-L676; L732-L846 | La distinzione EuroLLM standard vs Liara va preservata. La soluzione discussa (Liara per intent/tool selection e AILO/Gemma per estrazione) è un disegno proposto, non prova di un'integrazione completata. |
| 17–18 novembre 2026 | Il routing viene spostato verso Goose in Termux: gpt-oss-120B su Groq coordina, il router locale smista, e MiniCPM esegue i compiti con strumenti locali. Il limite TPM di Groq rende importante ridurre strumenti/prompt e delegare l'esecuzione ai modelli locali. | DECISIONE UTENTE + IMPLEMENTAZIONE TESTATA | Parte 2:L848-L900; L1748-L2452 | Coperto da AGENTIC_SYSTEM.md, ROUTING.md, GOOSE_ROUTER_INTEGRATION.md e storia router. La configurazione storica non equivale alla configurazione attiva del 26-11. |
| 18 novembre 2026 | Il router storico usa d1-omni-600M per classificazione, Groq gpt-oss-120B per coordinamento cloud e MiniCPM5 per subagenti/tool locali. Sono introdotte diete di strumenti e prompt per ruolo, e l'esecuzione sequenziale. | TEST/IMPLEMENTAZIONE RIFERITA | Parte 2:L1559-L1747; L2453-L3153; L3864-L5066 | Le decisioni sono ricostruite in ROUTER_PATCH_HISTORY.md e nell'audit del router. I singoli output di test non provano che il servizio sia tuttora in esecuzione. |
| 19 novembre 2026 | L'utente sceglie di partire dalla funzione agenda. Mindwtr viene integrato tramite snapshot data.json sincronizzato su Nextcloud/WebDAV e letto/scritto da Termux con rclone; calendario Android tramite adb. rish è preferito, con adb come ripiego, ma rish/Shevery non risulta operativo nei test riportati. | DECISIONE UTENTE; TEST CONFERMATO; LIMITE NOTO | Parte 2:L5167-L5758; Memoria Claude, scheda Agenda Mindwtr | AGENDA.md e AGENDA_REVIEW.md. Non descrivere rish come funzionante: la cattura di stato più recente lo conferma ancora non operativo. |
| 20 novembre 2026 | Lettura Mindwtr di task/progetti e scrittura di task tramite snapshot sono provate; una prima attività completata non appare nelle liste normali, mentre una nuova attività attiva compare dopo sync manuale. L'utente conferma “Sì, funziona”. | TEST CONFERMATO | Memoria Claude, scheda Agenda Mindwtr; Parte 2:L5759-L6343 | La scrittura è confermata per il flusso testato. Restano da distinguere task completati/nascosti, conflitti di sync e lettura di ritorno per eventi calendario. |
| 20–21 novembre 2026 | L'utente mette il rafforzamento del routing come priorità e chiede che d1-600M sia al centro di quasi tutti i processi. Il benchmark d1 e le prove successive mostrano buone prestazioni su intenti, ma limiti per decisioni sì/no più complesse; d1-3B Q8 è più accurato in alcuni test ma ha costo RAM rilevante. | DECISIONE UTENTE; TEST CONFERMATO; DA RICONCILIARE | Parte 2:L6436-L7250; Memoria Claude, scheda Goose ROUTER | ROUTING.md, MODELS.md, EXPERIMENTS.md. Non fondere i risultati di benchmark diversi: intent classification, risk2 e requires_action2 hanno set e soglie differenti. |
| 21 novembre 2026 | Goose delega a MiniCPM lettura task, creazione di un task Mindwtr e creazione/verifica di un evento nel calendario locale. È una prova end-to-end riuscita per quel percorso; vengono annotati elementi di prova da ripulire manualmente. | TEST CONFERMATO | Memoria Claude, scheda Agenda Mindwtr (voce 21-11) | Il codice agenda-v2 archiviato è stato poi confrontato esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale con il blocco v2 della Parte 2 (L5824): match esatto dopo normalizzazione dei newline e rimozione della sola newline finale. I dati personali/task di prova non vanno copiati nel repo. |
| 22 novembre 2026 | Viene prodotta una baseline documentale curata di 17 documenti. È esplicitamente dichiarato che non è una fotografia runtime. | STATO RIFERITO / BASELINE | Kai_Termux_Documentazione_2026-11-22.zip, README interno e manifest | Archivio storico preservato; non sostituisce le catture successive del 26-11. |
| 20–25 novembre 2026 | TermSearch viene definito come sottoprogetto separato con aggregatore hybrid, priorità Balanced, Qwen3.5-0.8B e modalità Quick/Balanced/Deep. Il formato strutturato JSON non risulta validato end-to-end; Brave/Tavily non sono configurati. | DECISIONE UTENTE + STATO RIFERITO | Conversazioni TermSearch nel contesto progetto; WEB_SEARCH.md, MODELS.md, registro esterni | Copertura documentale già buona. Il working tree locale TermSearch resta esterno e deve essere preservato; non è stato riacquisito da questo audit. |
| 26 novembre 2026 | Cattura read-only di router, launcher e configurazione Goose. Il router live viene normalizzato alla ricostruzione congelata; la configurazione Goose attiva usa custom provider kai_router su loopback 8080. I launcher fotografano Agenda, Coding, Chat (upstream+proxy), d1 e LLaMAntino. | AUDIT SORGENTE; NON TEST RUNTIME | ROUTER_AUDIT_2026-11-26.md; SOURCE_INVENTORY.md; archivio launcher SHA registrato nel manifest | PR #30 ha aggiunto ProcessSpecs configurativi per Agenda e Coding. Nessuna prova che i modelli fossero avviati al momento dell'audit; Chat e d1 restano fuori dagli specs. |
| 27 novembre 2026 | PR #30 è stata unita dopo CI verde (102 test router). La modifica aggiunge ProcessSpecs configurativi e audit di convergenza; non effettua deploy o cambiamenti al telefono. | MODIFICA REPO + CI | PR #30, merge commit 6513b4c7539687d85f1cc5ad78653e025efd915c | Stato repo aggiornato; convergenza della knowledge base ancora parziale. |

## Riconciliazioni e correzioni emerse

1. **Kai vs Goose:** Kai 9000 era l'interfaccia cloud prevista nella visione iniziale. La traiettoria operativa documentata si è spostata su Goose in Termux. Il custom provider storico chiamato kai_router non dimostra l'esistenza di un agente Kai separato né di un collegamento Kai ↔ Termux.
2. **Freebuff:** è una proposta iniziale, poi esplicitamente esclusa dall'utente per Goose. Non va inserito tra le dipendenze operative attuali.
3. **Rizzo-PII:** il requisito di confine è stabile: protezione dei dati diretti a provider remoti, mai filtro davanti alla chat umana. Rizzo-PII è token classification, non un normale modello chat GGUF di llama.cpp. L'utente ha scelto esplicitamente l'opzione A (microservizio Python separato), rimandandone l'implementazione; l'audit del 26-11 conferma che l'adapter non era importato dal router e che la suite non era stata eseguita. La ZDR di Groq è un motivo storico di priorità più bassa, non una garanzia per altri provider. Dettagli in PII_PIPELINE_AUDIT_2026-11-27.md.
4. **OpenCL:** la GPU Adreno/OpenCL è una capacità verificata sul dispositivo, ma la cronologia contiene anche build CPU-only. Per ogni binario la presenza del backend va provata separatamente.
5. **Agenda specialist:** AILO è destinato a estrazione da frasi italiane; Gemma-Cal ha un test riuscito su una chat multi-turno; Liara è stata testata come selettore di strumenti ma non è affidabile nel riempire argomenti complessi. Non sono intercambiabili.
6. **Modelli coding:** il fine-tune MiniCPM5 Fable5.1 è stato abbandonato; MiniCPM5 base è la scelta successiva. Spark-X2.6 resta un esperimento, non va riportato come worker corrente senza un nuovo test.
7. **d1:** il desiderio dell'utente che d1-600M sia quasi sempre coinvolto è una decisione di routing; non significa che debba classificare ogni singola richiesta in qualunque architettura futura, né che le sue decisioni sì/no siano affidabili senza benchmark specifico.
8. **Agenda/Mindwtr:** la scrittura snapshot è stata testata; il backend adb per calendario ha avuto errori transitori. rish via Shevery era preferito ma non funzionava. Le due vie non vanno rappresentate come equivalenti o entrambe operative.
9. **TermSearch:** la cronologia TermSearch è distinta dalle due esportazioni Kai+Goose. La sua documentazione è già sostanziale; il gap principale è la verifica del checkout locale modificato e la validazione end-to-end dello schema JSON.
10. **Data runtime:** nessuna delle chat o della memoria Claude autorizza a inferire che un processo sia attualmente attivo. Le catture del 26-11 sono sorgenti statiche; la CI del router è offline.

## Matrice documento canonico → copertura

| Area | Documenti/artefatti canonici | Esito dopo la cronologia |
|---|---|---|
| Visione, confine cloud/locale, principi | VISION.md, ARCHITECTURE.md, DECISIONS.md | Buona; mantenere i cambi di traiettoria storici e distinguere Kai da Goose |
| Goose, router e tool calling | AGENTIC_SYSTEM.md, ROUTING.md, ROUTER_PATCH_HISTORY.md, GOOSE_ROUTER_INTEGRATION.md, apps/router/ | Buona per decisioni e codice mantenuto; test runtime/deploy non effettuati |
| Modelli e benchmark | MODELS.md, MODEL_SOURCES.md, config/models.yaml, EXPERIMENTS.md | Parziale: serve ledger modello-per-modello con hash GGUF, stato file e prove aggiornate |
| Agenda/Mindwtr | AGENDA.md, AGENDA_REVIEW.md, archive/recovered-2026-11-22/agenda-v2.py | Parziale: manca confronto sorgente agenda catturata il 26-11 contro snapshot archiviato |
| Privacy/PII | LIARA_*.md, adapter catturato, audit router | Incompleta: manca distinta end-to-end dei componenti, dipendenze e flussi provider/log |
| TermSearch | WEB_SEARCH.md, MODELS.md, deps/external-projects.yaml, repo esterno | Buona a livello documentale; checkout locale non riacquisito |
| Preferenze operative | README.md, docs/development/DEVELOPMENT_WORKFLOW.md | Buona: un comando alla volta, blocchi pronti, interpretazione output; non fare modifiche runtime senza autorizzazione |

## Gap prioritari residui

1. **Agenda:** confrontare agenda.py e agenda.json del bundle 26-11 con agenda-v2.py e la documentazione archiviata; riportare diff, hash, compatibilità e test mancanti.
2. **PII:** inventario completo di detector, runtime, modelli, mapping pseudonimi↔originali, storage, redazione log, gateway e provider; testare il flusso senza inviare dati reali.
3. **Modelli:** costruire un registro probatorio con nome/repo, quantizzazione, file/hash, backend, porta, ruolo, test riusciti/falliti, decisione (adottato/scartato/esperimento) e data ultima verifica.
4. **TermSearch:** acquisire una nuova fotografia read-only del working tree locale, preservando tutte le modifiche non committate; verificare schema JSON e aggregatore in modo end-to-end.
5. **Runtime/Goose:** verificare in modo autorizzato streaming del custom provider, stato processi, disponibilità modelli e parametri; nessuna verifica live è implicita nella CI.
6. **Automazione della tracciabilità:** collegare ogni decisione nuova a fonte, data, stato, documento canonico e prova, aggiornando manifest e registri nella stessa modifica.

## Esito

**La cronologia è ora ricostruita a livello di tappe e decisioni principali, ma la knowledge base non è ancora completa né interamente riconciliata.** La parte Kai/Goose è sufficientemente ricostruita per distinguere l'evoluzione architetturale e le prove chiave; restano da chiudere soprattutto agenda, PII, inventario dei modelli e checkout locale TermSearch. Non dichiarare convergenza completa finché questi quattro filoni non sono verificati e collegati alle fonti.


## Integrazione dell'export OpenAI — 27 novembre 2026

È stato esaminato l'export del progetto OpenAI: 58 conversazioni su 59 nello ZIP, dal 20 al 27 novembre; la 59ª conversazione (TermSearch (7)) è stata poi fornita separatamente. La copertura testuale effettiva è 59/59. Archivio, hash, provenienza e matrice tema→documento sono in [CHAT_EXPORT_AUDIT_2026-11-27.md](CHAT_EXPORT_AUDIT_2026-11-27.md). Non si importano le trascrizioni integrali nel repository.

| Data | Decisione / fatto | Classe | Traccia e stato |
|---|---|---|---|
| 22–25 novembre | Rizzo-PII: microservizio Python standalone autenticato su 8098; 14/14 test servizio, 6/6 adapter e test E2E sintetico prepare/restore con token monouso riportati superati. | TEST CONFERMATO STORICO | Chat Rizzo-PII (serie 1–19); dettaglio e limiti in PII_PIPELINE_AUDIT_2026-11-27.md. Non equivale a installazione del pacchetto router. |
| 24–25 novembre | Pacchetti d'integrazione router preparati e testati su copie/mock; installazione non completata perché lo ZIP non era disponibile nella sessione successiva. | STATO RIFERITO / NON INSTALLATO | Chat Rizzo-PII (18–19). Router senza gate PII dimostrato. |
| 20–26 novembre | TermSearch conferma architettura hybrid/Balanced, Qwen3.5-0.8B già configurato e ruoli specialistici; la proposta d1 shadow TS-D01 termina con richiesta di autorizzazione senza risposta affermativa nell'export. | DECISIONE UTENTE + PROPOSTA NON AUTORIZZATA | TermSearch e TermSearch (14); WEB_SEARCH.md. Preservare working tree dirty. |
| 26 novembre | RAG local-first con SQLite/FTS5 e Embedding Gemma 2, sqlite-vec da verificare, Atlas opzionale. | PROPOSTA | Creare un sistema RAG; formalizzata in RAG_ARCHITECTURE_DECISION_2026-11-26.md. |
| 26 novembre | Qwen3-Reranker-0.6B accettato come candidato iniziale; mxbai 1.5B e Qwen 4B restano alternative da benchmarkare. | DECISIONE DI VALUTAZIONE, NON INSTALLAZIONE | Confronta modelli reranker GGUF; MODEL_CANDIDATES_AND_LIKES_2026-11-26.md. |
| 26 novembre | Likes Hugging Face classificati in modelli presenti, pianificati, da valutare e riferimenti documentali; AILO Events/Search e Qwen3.5/Qwen3-Reranker sono distinti. | DECISIONE DI CLASSIFICAZIONE | Accesso modelli preferiti; catalogo dedicato. |
| 20 novembre | LanguageTool aggiunto come dipendenza candidata, con valutazione standalone Java e consumer da scegliere. | DECISIONE DI VALUTAZIONE | LanguageTool; PR #12 aperta, nessuna installazione. |
| 26 novembre | Liara Toolkit aggiunto come riferimento; il runtime compatibile deve rispettare il contratto nativo, con gate semantico e consenso lato runtime; TTS/STT fuori ambito. | DECISIONE UTENTE / DESIGN | Liara Toolkit; documenti LIARA_* già registrati. Nessun test nuovo su Termux. |
| 26 novembre | Registro centralizzato delle porte richiesto e pubblicato; nuove prove storiche collocano il microservizio PII su 8098. | DECISIONE UTENTE + TEST STORICO | PORTS.md aggiornato. |
| 25 novembre | Renderer Markdown Goose in tempo reale, estetica ibrida, senza markup grezzo; Figlet/Gangshit solo banner opzionali. | DECISIONE DI DESIGN | Script stile Markdown; GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md. Non implementato. |
| 26–27 novembre | Termoose è il repository fonte del codice proprietario; progetti upstream e TermSearch restano separati; GitHub iniziale, Gitea Disroot futura. | DECISIONE UTENTE | Creare repository progetto; REPOSITORY_STRUCTURE.md e roadmap. |

**Limite cronologico aggiornato:** la chat TermSearch (7) è l'unica conversazione fallita nello ZIP, ma il suo testo integrale è stato fornito separatamente il 27 novembre. La copertura testuale effettiva è quindi 59/59; il file ZIP resta invariato e il suo hash continua a identificare la copia originale.

## Conversazione TermSearch (7) recuperata — 25 novembre 2026

Il 27 novembre l'utente ha fornito il testo integrale della conversazione con timestamp 25-11-2026 19:05:40 +01:00, ID `6b072373-3168-83ed-97e4-97cdac92d7c7`, che l'export ZIP aveva marcato `Failed to fetch`.

| Data | Decisione / fatto | Classe | Traccia e stato |
|---|---|---|---|
| 25 novembre | Qwen3.5-0.8B deve mantenere thinking attivo; il template termina con il token di apertura `<think>`. La build llama.cpp b12212 espone `--reasoning-budget`. | REQUISITO UTENTE + TEST CONFIGURAZIONE | TermSearch (7); sintesi in TERMSEARCH_QWEN_REASONING_2026-11-25.md |
| 25 novembre | Senza budget controllato, il test con max_tokens 3072 ha prodotto 11.378 caratteri di reasoning, zero content e finish_reason length. | TEST CONFERMATO | TermSearch (7); diagnosi del consumo del budget generativo |
| 25 novembre | Con reasoning budget 512 e max_tokens 1024: 2.315 caratteri reasoning, 208 content, finish_reason stop. | TEST CONFERMATO | TermSearch (7); prova riuscita di thinking + risposta finale |
| 25 novembre | L'utente approva 1536 token reasoning, contesto 8192 e max output almeno 3072. | DECISIONE UTENTE | TermSearch (7); 1536 è obiettivo approvato, non risultato del test 512 |
| 25 novembre | Il tentativo di riavvio con budget 1536 fallisce per porta 8093 occupata; /health continua a rispondere ok e la conversazione termina prima del controllo PID/ss. | TEST FALLITO / DA RICONCILIARE | TermSearch (7); non dimostra che 1536 sia attivo |

## Esito aggiornato

La copertura testuale delle conversazioni OpenAI è ora 59/59: 58 file Markdown nello ZIP e TermSearch (7) fornita separatamente. La cronologia continua a distinguere decisioni, test storici, proposte e implementazioni effettive. Restano da verificare stati runtime e checkout locali; la copertura conversazionale completa non equivale a convergenza tecnica completa.
