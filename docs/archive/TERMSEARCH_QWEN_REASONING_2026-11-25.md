# TermSearch — Qwen3.5 thinking e budget di ragionamento

**Fonte:** conversazione `TermSearch (7)` fornita integralmente il 27 novembre 2026; timestamp interno 25-11-2026 19:05:40 +01:00.  
**Modello del servizio nella chat:** gpt-6-mini.  
**Ambito:** diagnosi e configurazione del server Qwen3.5-0.8B in Termux. Questa nota documenta prove e decisioni della conversazione; non è una verifica runtime attuale.

## Requisito utente

Qwen3.5 deve mantenere attivo il thinking e ragionare prima di formulare la risposta finale. Il motivo esplicitato dall'utente per aver scelto un modello da 0.8B è il suo contesto elevato: non si vuole eliminare il thinking per ottenere una risposta più rapida o aggirare il problema con un modello diverso.

L'utente ha inoltre chiarito che un budget di reasoning ragionevolmente ampio è utile per selezionare le informazioni da riportare nel summary: il modello deve confrontare fonti, eliminare ridondanze e decidere cosa includere, poi produrre soltanto il contenuto necessario. Ha accettato come configurazione di lavoro un budget di 1536 token.

## Ambiente e diagnosi osservati

- GGUF: `Qwen3.5-0.8B-Q4_0.gguf`.
- Path riportato: `$HOME/models/termsearch/Qwen3.5-0.8B-Q4_0.gguf`.
- Server: `$HOME/llama.cpp/build/bin/llama-server`.
- Build riportata: llama.cpp `0.9.0-dev`, build 12212, commit `d757b9e99`, Android aarch64.
- Processo iniziale: bind `127.0.0.1:8093`, contesto `-c 8192`, GPU offload `-ngl 99`.
- Librerie Android necessarie per il percorso GPU: `LD_LIBRARY_PATH=/vendor/lib64`.
- Template verificato tramite `/apply-template`: il prompt termina con `<|im_start|>assistant\n<think>\n`, quindi il modello entra nella fase di thinking.
- La build espone `--reasoning`, `--reasoning-format`, `--reasoning-effort`, `--reasoning-budget` e `--reasoning-budget-message`.

### Test senza budget di reasoning controllato

Richiesta con `max_tokens: 3072`, `enable_thinking: true`, `reasoning_format: deepseek`:

| Campo | Risultato |
|---|---:|
| HTTP | 200 |
| reasoning_content | 11.378 caratteri |
| content | 0 |
| finish_reason | `length` |

La generazione ha esaurito il budget complessivo nel reasoning senza produrre risposta finale. Il test non dimostra un difetto del template; il prompt applicato era quello atteso.

## Test riuscito con reasoning budget 512

Il server è stato riavviato con:

```bash
--reasoning on
--reasoning-format deepseek
--reasoning-budget 512
--reasoning-budget-message "Il ragionamento è sufficiente. Interrompilo e fornisci ora la risposta finale in modo conciso."
```

Il processo è stato avviato mantenendo `-c 8192`, `-ngl 99`, alias `termsearch-qwen35`, bind locale su porta 8093 e `LD_LIBRARY_PATH=/vendor/lib64`. Il log ha riportato `model loaded`, il server in ascolto e `/health` con `{"status":"ok"}`.

Test streaming successivo, con `max_tokens: 1024` e thinking attivo:

| Campo | Risultato |
|---|---:|
| HTTP | 200 |
| reasoning_content | 2.315 caratteri |
| content | 208 caratteri |
| finish_reason | `stop` |

Il modello ha restituito una risposta finale italiana di due frasi (il testo era più lungo del limite stilistico richiesto, ma non vuoto o troncato). È quindi **testato** che, in quella configurazione, il budget reasoning 512 ha consentito sia reasoning separato sia risposta finale.

## Decisione utente: budget 1536

L'utente ha osservato che un budget di reasoning almeno pari alla lunghezza attesa del summary potrebbe lasciare al modello spazio per decidere attentamente cosa includere, prima di sintetizzare. La distinzione discussa è:
- context window: capacità di considerare prompt, fonti e cronologia;
- reasoning budget: spazio per la fase di ragionamento;
- max output tokens: limite complessivo della generazione, che deve lasciare spazio sia al reasoning sia alla risposta.

L'assistente ha proposto 1536 token come budget standard, con 2048 come possibile valore per ricerche particolarmente dense, e `max_tokens` almeno 3072. L'utente ha risposto: **«Va bene, allora andiamo»**.

Configurazione approvata come obiettivo:

| Parametro | Valore |
|---|---:|
| Context window | 8192 |
| Reasoning | ON |
| Reasoning format | `deepseek` |
| Reasoning budget | 1536 |
| Max output tokens nelle richieste | almeno 3072 |
| Bind | `127.0.0.1:8093` |
| GPU offload | `-ngl 99` |

Il valore 1536 non deriva da un test riuscito in questa conversazione: è una decisione accettata dopo il test 512.

## Esito del tentativo di passaggio da 512 a 1536

Il tentativo di riavvio ha usato `pkill -x llama-server`, seguito dall'avvio con `--reasoning-budget 1536`. Il nuovo processo (PID riportato 12559) è terminato con errore di bind:

```text
couldn't bind HTTP server socket, hostname: 127.0.0.1, port: 8093
server_run_i: exiting due to HTTP server error
```

Subito dopo, `/health` sulla porta 8093 rispondeva ancora `{"status":"ok"}`, prova che un altro processo continuava a servire la porta. La conversazione termina con la richiesta di identificare il processo tramite `ps` e `ss`; non contiene l'output di quel controllo.

**Conclusione probatoria:** il server con budget 512 è stato avviato e testato con successo. Il passaggio a 1536 è stato approvato ma il tentativo di sostituzione non è riuscito per conflitto sulla porta. Questa conversazione non dimostra che il server effettivamente rimasto in ascolto avesse il budget 1536, né identifica il PID finale.

## Conseguenze per l'integrazione TermSearch

1. Il provider Qwen deve mantenere il thinking attivo; non disabilitare `enable_thinking` per evitare `finish_reason: length`.
2. Il client OpenAI-compatible deve poter passare i parametri reasoning specifici di llama.cpp, senza applicarli indiscriminatamente agli altri provider.
3. Il parser deve mantenere separati `reasoning_content` e `content`; il reasoning non deve essere esposto come summary all'utente.
4. `finish_reason: length`, content vuoto, JSON vuoto o output troncato devono essere trattati come errore di generazione e non come sintesi valida.
5. Il preset di Qwen deve distinguere context window, reasoning budget e max output tokens.
6. Il valore 1536 è la configurazione approvata nella conversazione, ma prima di dichiararlo attivo occorre verificare il launcher/processo effettivo e fare un test streaming che mostri reasoning e content con `finish_reason: stop`.
7. Il budget non va scelto come rapporto matematico fisso rispetto alla lunghezza del summary: dipende anche dalla densità delle fonti e dalla complessità del confronto.

## Stato

- **Requisito thinking attivo:** decisione utente.
- **Contesto 8192:** configurazione osservata e mantenuta nei comandi di avvio della chat.
- **Budget 512:** test riuscito.
- **Budget 1536:** approvato; tentativo di avvio fallito per porta occupata; stato finale non verificato in questa conversazione.
- **Integrazione permanente nel launcher TermSearch:** non documentata come completata qui.
- **Stato runtime attuale:** non deducibile da questa fonte.

La conversazione integrale non viene duplicata nel repository; questa sintesi conserva i risultati e i limiti probatori.
