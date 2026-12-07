# Esperimenti e risultati

## Router / Goose

### Elenco file e conteggio
**[CONFERMATO - TEST storico, 22 nov]** Goose/GPT-OSS ha delegato operazioni a MiniCPM; esecuzione sequenziale osservata; risposta ridotta a circa 40 righe più conteggio; conteggio riportato 92 file; durata 163 secondi, circa 90 attribuiti al cold start. Non usare come benchmark warm.

### Task Mindwtr
**[CONFERMATO - TEST storico, 21 nov]** Lettura task, creazione tramite MiniCPM e verifica scrittura; creazione evento calendario e rilettura. Dati di prova da verificare e ripulire manualmente.

## d1

### d1-omni-600M
La memoria riporta risultati diversi secondo benchmark e prompt: in un test 11/12 intenti con confidenza sufficiente corretti; in altro test più ampio qualità complessiva inferiore e decisioni sì/no inaffidabili. Conclusione prudente: classificazioni semplici validate con soglia/fallback; mai sicurezza, conferme o autorizzazioni.

### d1-3B Q8_0
Risultati favorevoli su criteri strutturati espliciti, ma circa 2,2 GB RAM e incompatibilità pratica con MiniCPM simultaneo nelle condizioni misurate. Da ripetere.

### d1-3B Q4_K_M
**[ESPERIMENTO FALLITO]** La versione GPU riportata rispondeva sistematicamente "no" con confidenza alta. Non usare senza nuova validazione indipendente.

## Modelli specialistici

- **gemma-cal E4B:** test storico in italiano su agenda riuscito, circa 2–2,6 t/s CPU.
- **Liara 1.7B:** tool call formalmente corretta, ma argomenti multi-campo errati.
- **Spark-X2.6-4B:** fork llama.cpp testato, script avvio non completato nella memoria.
- **LFM2.5:** test proxy riuscito con `finish_reason: stop`, ma tempi lunghi; porta/configurazione variano tra fotografie.


### Liara-EuroLLM-1.7B — prove storiche e prossimo protocollo

**[ESPERIMENTO STORICO — non ripetuto in questo aggiornamento]** Le prove su Termux usavano il GGUF Q8_0, llama.cpp con ChatML, contesto 4096, 4 thread, `-ngl 99` e porta locale 8091. Il processo `llama-server` è stato terminato con `Killed` in almeno due prove; la causa non è stata accertata. Non assumere che sia certamente OOM, ma considerare stabilità/memoria il primo gate tecnico.

Risultati semantici storici:
- schema sperimentale multi-campo `crea_evento(data, ora, titolo, luogo)`: testo evento inserito in `data`, perdita di campi e gestione incompleta di richieste multi-evento;
- schema sperimentale a campo singolo `aggiungi_agenda(richiesta)`: richiesta multi-evento ridotta a «palestra»;
- testo «comprare il latte» abbreviato in «comprare latte»;
- tool semplice `meteo(citta)`: valore «Milano» corretto;
- richiesta informativa senza tool: risposta testuale senza marker.

Gli schemi usati erano sperimentali e non dimostrati equivalenti al catalogo del fine-tuning. Il protocollo `<tool_call>` e JSON risultava formalmente presente; ciò non prova la correttezza degli argomenti.

**Piano corrente:** [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md). È un protocollo pianificato, non un report di esecuzione. Impone Fase 0 documentale, T0 caricabilità/memoria, test protocollo, regressione storica, tool selection, fedeltà semantica, parser, ReAct, consenso e confronto standalone/Goose. I test iniziali usano soltanto fixture sintetiche e tool mock; nessuna scrittura reale su agenda o Mindwtr.

## Regole per nuovi benchmark

Registrare runtime/commit e versione modello, quantizzazione e chat template, prompt esatto, dataset/scoring, hardware/RAM/backend, cold e warm latency, token/chiamate, output grezzo, errori, limiti e decisione finale. Non confrontare condizioni diverse senza annotarle.

### LFM2.5 tramite proxy locale 8087 — 8 dicembre 2026

**[DICHIARATO - DATA]** L'utente ha riportato HTTP 200 sulle porte 8087 (proxy chat) e 8097 e una richiesta LFM2.5 completata tramite 8087: `finish_reason: stop`, 203 token usati su 1024, 44 secondi, velocità riportata 7,25 token/s. Risposta finale riportata: «Lo sposterò tramite Google Calendar.»

Questo risultato conferma soltanto la raggiungibilità del percorso chat nel controllo eseguito dall'utente. Non verifica il classifier locale 8083, la provenienza di `KAI_ROUTER_KEY`, il launcher provider-backed della PR #130 o il collegamento Goose → broker. Non è stato eseguito alcuno smoke Goose.

