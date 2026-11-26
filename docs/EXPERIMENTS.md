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

## Regole per nuovi benchmark

Registrare runtime/commit e versione modello, quantizzazione e chat template, prompt esatto, dataset/scoring, hardware/RAM/backend, cold e warm latency, token/chiamate, output grezzo, errori, limiti e decisione finale. Non confrontare condizioni diverse senza annotarle.