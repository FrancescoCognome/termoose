# Cronologia delle patch del router Goose

**Fonti:** Kai + Goose - Parte 2.md, fino al 22 novembre 2026.  
**Natura:** ricostruzione documentale delle modifiche e sequenza applicata al sorgente congelato; non è una verifica runtime.

Il file ricostruito è conservato in `archive/recovered-2026-11-22/router-last-tested.py.gz`. Metodo, hash, controlli statici e limiti: [ROUTER_RECONSTRUCTION.md](ROUTER_RECONSTRUCTION.md).

## Punto di partenza

Lo snapshot archiviato router-v4.py contiene il primo router integrato con Goose, provider cloud Groq e backend locali. Non coincide con l'ultima versione usata: la conversazione applica ulteriori patch direttamente a ~/kai-ecosystem/scripts/router.py.

## Evoluzione ricostruita

| Ordine | Modifica | Evidenza / risultato |
|---|---|---|
| 1 | Routing OpenAI-compatible e classificazione delle richieste; backend locali e cloud | Router v4 avviato e usato da Goose |
| 2 | Separazione richiesta principale/subagente; dieta cloud con dynamic_task__create_task e subagent__execute_task | GPT-OSS coordina; i subagenti vengono inoltrati al worker locale |
| 3 | Prompt coordinatore con istruzioni di delega e verifica | Riduzione del prompt cloud rispetto alla richiesta Goose completa |
| 4 | Gestione del rate limit Groq basata sulle intestazioni con token residui e replenishment continuo | Il test successivo ha ridotto il tempo da circa 2 minuti a 22 secondi per il compito di prova, senza 429 |
| 5 | Guardia per pattern distruttivi nelle risposte locali non-streaming | Blocco, conferma e autorizzazione temporanea verificati in sessione |
| 6 | Wrapper/entrypoint kai per sessione e compito singolo; wake-lock | Uso di kai e kai "compito" documentato |
| 7 | Prompt con comando agenda, data/ora Europe/Rome e verifica post-scrittura | Goose/GPT-OSS ha delegato lettura e creazione task/evento; rilettura riuscita |
| 8 | Banco di prova delle domande decisionali d1; criteri intent2 e shadow logging | Decisioni registrate senza alterare tutto il routing |
| 9 | Dieta condizionata per i subtask: agenda/matematica con confidenza almeno 0,7 ricevono solo developer__shell | Log di prova: agenda 0,87; matematica 0,80; coding 0,42 non supera la soglia |
| 10 | Esecuzione sequenziale con un solo worker locale | execution_mode sequential osservato nelle chiamate |
| 11 | Riduzione output lunghi a prime 40 righe più totale; conteggi con comando | Elenco home con 92 file, output abbreviato e totale corretto |
| 12 | Aumento max_tokens coordinatore da 800 a 2000; limitatore considera al massimo 600 token di output | Risposta finale non troncata nel test conclusivo |

## Configurazione e comportamento finali riportati

- Coordinatore: Groq / openai/gpt-oss-120b.
- Router: 127.0.0.1:8080, API OpenAI-compatible.
- d1-omni-600M: endpoint storico 8083; classificazione intent2; shadow log in logs/decisions.jsonl.
- Worker: MiniCPM5-2B su 8086, con developer__shell e developer__text_editor; per task agenda/matematica può essere limitato alla sola shell.
- Richieste principali con strumenti: cloud, con due tool consentiti.
- Subtask: worker locale, serializzato.
- Il router avvia/ferma i backend a seconda del compito e mantiene un solo modello pesante alla volta.
- Modalità cloud disattivabile storicamente con KAI_CLOUD=0; non certificata nella baseline.

## Risultati conclusivi riportati

La prova finale del 22 novembre ha prodotto:
- lettura task Mindwtr: 51 secondi;
- calcolo 18% di 2450 tramite comando: 43 secondi, risultato 441;
- elenco file: 92 elementi, prime righe mostrate e totale corretto, 163 secondi con circa 90 secondi di cold start.

Il log mostrava chiamate subagent in modalità sequential e nessun finish_reason=length nella risposta cloud finale.

## Limiti esplicitamente noti

- Guardia di sicurezza non applicata alle risposte in streaming.
- Pattern di comandi pericolosi non equivalgono a una sandbox.
- d1-600M non è affidabile per decisioni binarie di rischio, conferma o autorizzazione.
- d1-3B Q8_0 era accurato su domande esplicite ma troppo costoso in RAM accanto a MiniCPM.
- Il cold start dei backend pesa molto sul tempo totale.
- Alcune prove erano state fatte con modelli spenti dopo il riavvio; non confrontare direttamente i tempi warm/cold.
- Stato dei processi e configurazioni successivo al 22 novembre non noto.

## Confronto con il sorgente live — 26 novembre 2026

Il sorgente live acquisito da Termux è stato normalizzato rimuovendo tre duplicazioni ridondanti e invertendo la sanitizzazione del prefisso Authorization. Il risultato coincide byte-per-byte con l'artefatto congelato: SHA256 `ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41`, 23.356 byte.

Le duplicazioni riguardano la definizione `CONFIRM`, un ramo di autorizzazione in `relay()` e il blocco di conferma in `do_POST()`. La cattura non ha modificato il dispositivo né verificato l'esecuzione live. I dettagli sono in [ROUTER_AUDIT_2026-11-26.md](ROUTER_AUDIT_2026-11-26.md).

## Lavoro ancora necessario

La ricostruzione è completa e la provenienza del sorgente live è stata confrontata. Restano da correggere in una copia mantenuta i difetti di sicurezza e lifecycle, costruire test deterministici per streaming, autorizzazione, dieta strumenti e gestione backend, definire il mapping ai contratti v1 e preparare un piano di attivazione/rollback. Non modificare il runtime Termux durante queste attività.
