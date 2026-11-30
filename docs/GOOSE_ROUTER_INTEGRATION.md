# Integrazione Goose ↔ Kai Router

**Stato:** configurazione attiva acquisita in sola lettura il 26 novembre 2026; protocollo dichiarato OpenAI-compatible; compatibilità end-to-end ancora da testare.

## Configurazione attiva osservata

Radice XDG usata dai launcher: `~/goose-xdg`.

File provider: `~/goose-xdg/goose/custom_providers/kai_router.json`.

| Proprietà | Valore osservato | Interpretazione |
|---|---|---|
| `name` | `kai_router` | ID provider personalizzato |
| `engine` | `openai` | Provider OpenAI-compatible |
| `base_url` | `http://127.0.0.1:8080/v1/chat/completions` | Endpoint Chat Completions completo |
| `requires_auth` | `false` | Goose non richiede autenticazione provider |
| `models[0].name` | `kai-router` | ID modello esposto a Goose |
| `models[0].context_limit` | `16384` | Limite dichiarato al client Goose, non misura del contesto effettivo di ogni backend |
| `api_key_env` | presente, valore non registrato | Nome variabile oscurato; non è stato copiato nel repository |
| `supports_streaming` | assente | Il file non dichiara esplicitamente il supporto streaming |

Il file `config.yaml` attivo riporta inoltre:

- `GOOSE_PROVIDER=kai_router`
- `GOOSE_MODEL=kai-router`
- `GOOSE_ENABLE_ROUTER=false`
- `GOOSE_MODE=auto`
- `GOOSE_CONTEXT_STRATEGY=summarize`
- estensione `developer` abilitata
- telemetria disabilitata

`GOOSE_ENABLE_ROUTER` controlla la distinta funzionalità sperimentale Goose di selezione intelligente degli strumenti; non seleziona né disattiva il provider LLM. Il provider resta selezionato tramite `GOOSE_PROVIDER=kai_router`.

## Diagnostica: router strumenti interno di Goose

Il **router degli strumenti di Goose** è distinto dal Kai Router HTTP su `127.0.0.1:8080`.

Quando la funzionalità Goose *Tool Selection Strategy* è attiva, Goose espone al modello lo strumento interno `router__llm_search`. Il modello lo usa per cercare gli strumenti pertinenti in un'estensione (per esempio `developer`); Goose restituisce poi le definizioni selezionate al modello. La funzionalità è controllata da `GOOSE_ENABLE_ROUTER` e non cambia il provider LLM. Riferimento: [Goose — Research → Plan → Implement, sezione LLM Tool Discovery](https://goose-docs.ai/docs/tutorials/rpi/).

Indizi diagnostici:

- L'output CLI `llm_search | router` con `extension_name`, `k` e `query` identifica la ricerca strumenti interna di Goose, non una richiesta al dispatcher Termoose `apps/router/dispatcher.py`.
- L'errore `tool_use_failed: attempted to call tool 'NOME' which was not in request.tools` significa che il provider ha rifiutato una tool call il cui nome non era presente nell'elenco degli strumenti della richiesta corrente. Da solo non dimostra se il nome errato provenga da una selezione obsoleta, da un risultato di ricerca strumenti non corretto o da una tool call generata dal modello.
- Il nome `todo__read` non è una tool call del Kai Router e non compare nell'allowlist del dispatcher Termoose. Non va aggiunto all'allowlist per aggirare l'errore.

### Profili Goose distinti

Il profilo predefinito `~/.config/goose` e il profilo dedicato `~/goose-xdg/goose` sono configurazioni separate. Senza `XDG_CONFIG_HOME=$HOME/goose-xdg`, il comando `goose` usa il profilo predefinito. `GOOSE_PATH_ROOT` non seleziona il profilo XDG.

Il registro storico Kai + Goose documenta questa sequenza:

1. Una prova avviata senza il profilo XDG dedicato ha mostrato `llm_search | router` e l'errore `todo__read` non presente in `request.tools`.
2. Un'altra prova con il selettore interno attivo ha prodotto lo stesso tipo di errore per `developer__shell`.
3. Dopo aver copiato la configurazione dedicata in `~/goose-xdg/goose/config.yaml`, con `GOOSE_ENABLE_ROUTER: 'false'`, e aver avviato Goose con `XDG_CONFIG_HOME=$HOME/goose-xdg`, la prova è riuscita: l'output ha mostrato `shell | developer` e il router Kai ha ricevuto la richiesta.

La prova storica riuscita è evidenza del percorso corretto, non una verifica dello stato attuale del dispositivo. L'ultimo tentativo analizzato in questa sessione ha invocato `goose run` senza `XDG_CONFIG_HOME`; quindi non ha selezionato esplicitamente il profilo dedicato. La verifica della configurazione effettiva usata da quel tentativo resta necessaria.

**Regola operativa:** per usare il profilo Kai dedicato, invocare Goose tramite il launcher che imposta `XDG_CONFIG_HOME=$HOME/goose-xdg`, oppure impostare esplicitamente tale variabile. Verificare che il relativo `config.yaml` contenga `GOOSE_ENABLE_ROUTER: 'false'`. Non affidarsi alla sola variabile d'ambiente omonima: nel registro storico una sua impostazione senza selezionare il profilo XDG non ha impedito l'uso del selettore interno. Non avviare test live finché il Kai Router non è disponibile e il test non è autorizzato.

## Conseguenze architetturali

1. Il confine esterno da mantenere è l'API OpenAI Chat Completions su loopback, non il contratto interno Termoose `message-envelope-v1`.
2. Il router deve gestire richieste con strumenti Goose e restituire risposte Chat Completions compatibili, incluse le risposte con tool calls.
3. Il server storico implementa un percorso SSE, ma la configurazione Goose osservata non contiene `supports_streaming`. Non presumere che Goose usi o disabiliti lo streaming: verificarlo contro la versione installata di Goose e con fixture di protocollo.
4. `context_limit=16384` è metadata lato Goose. Non autorizza a trattare 16.384 token come capacità garantita per ciascun modello selezionato dal router.
5. `requires_auth=false` descrive la configurazione corrente, non una scelta di sicurezza da copiare automaticamente in ogni deployment. Il router storico ascolta su loopback e non implementa autenticazione applicativa; il rischio per processi locali resta aperto.
6. La configurazione e gli eventuali segreti restano esterni al repository. Nel repository si registrano solo schema, nomi logici e valori non sensibili.

## Contratto di test dell'adattatore

Prima di dichiarare l'integrazione conforme, i test devono coprire:

- richiesta Chat Completions minima e preservazione di `model`, `messages`, `stream` e parametri supportati;
- tool definitions e tool calls, inclusi più tool call e argomenti JSON frammentati nello streaming;
- risposta assistant testuale, risposta con tool calls, finish reason e usage quando disponibile;
- SSE: ordine dei chunk, `data: [DONE]`, chiusura anticipata, errore upstream e timeout;
- errori HTTP upstream e payload non validi, senza esporre credenziali o contenuti privati nei log;
- limite del body, comportamento concorrente e protezioni tool fail-closed;
- coerenza tra contesto dichiarato a Goose e limiti dei backend effettivamente selezionati.

I test iniziali devono usare fixture sintetiche/offline. Un test live sul dispositivo richiede una successiva autorizzazione esplicita e non è parte di questa documentazione.

## Riferimenti esterni

La documentazione Goose descrive i custom provider OpenAI-compatible come file JSON con `engine`, `base_url`, `models`, `requires_auth` e il flag opzionale `supports_streaming`. La configurazione acquisita usa la forma endpoint completa `/v1/chat/completions`, come nell'esempio documentato.

- [Goose — Configure LLM Provider / Custom Provider](https://goose.vcorp.ai/docs/getting-started/providers/)
- [Goose — Environment Variables](https://goose.vcorp.ai/docs/guides/environment-variables/)


### Comandi operativi: `goose session` e `kai`

Sul dispositivo sono presenti due percorsi distinti:

- **`goose session`** avvia una sessione Goose direttamente. Se `XDG_CONFIG_HOME` non è impostata, usa il profilo predefinito `~/.config/goose` (nel controllo del 30 novembre 2026: provider `groq`, modello `openai/gpt-oss-120b`, `GOOSE_ENABLE_ROUTER=true`). È il percorso standard, non quello del Kai Router locale.
- **`kai`** passa attraverso il launcher Kai e seleziona il profilo dedicato `~/goose-xdg/goose`. I launcher verificati `goose-auto.sh` e `goose-local.sh` impostano `XDG_CONFIG_HOME=$HOME/goose-xdg`, `GOOSE_PROVIDER=kai_router`, `GOOSE_MODEL=kai-router` e `GOOSE_ENABLE_ROUTER=false`.

Per una chiamata CLI non interattiva al provider locale, usare esplicitamente `$HOME/kai-ecosystem/scripts/goose-local.sh run ...`; non sostituirla con `goose run ...` diretto. Per la sessione interattiva dell'ecosistema usare `kai`. Non confondere i due profili e non copiare la configurazione privata nel repository.

La verifica del 30 novembre 2026 ha confermato che il comando diretto `goose run` senza XDG ha usato il profilo predefinito, mentre i file dei launcher puntano al profilo Kai. I valori runtime sono una fotografia di quella verifica e possono cambiare.


### Verifica end-to-end minima (30 novembre 2026)

Dopo l'avvio supervisionato del Kai Router con `KAI_CLOUD=1`, il controllo `GET http://127.0.0.1:8080/status` ha restituito `cloud: true`; il processo `scripts/router.py` risultava attivo. I backend `agenda`, `coding` e `chat` erano indicati come inattivi in quel momento.

È stato poi eseguito, con autorizzazione, un singolo test non interattivo tramite `$HOME/kai-ecosystem/scripts/goose-local.sh run`, con `--no-session`, un solo turno e istruzione esplicita di non chiamare strumenti. La risposta ricevuta è stata esattamente `KAI_ROUTER_OK`.

**Esito:** percorso base Goose → Kai Router → provider cloud Groq verificato per una risposta testuale senza tool call. Questo test non valida il protocollo tool-calling, lo streaming, né i backend agenda/coding/chat.

### Smoke test di delega con comando shell (30 novembre 2026)

Dopo il test testuale, è stato autorizzato un singolo test innocuo tramite il launcher `goose-local.sh`. L'istruzione chiedeva di eseguire una sola volta il comando esatto `printf 'TAB_TOOL_CALL_OK\\n'`, senza altri strumenti o modifiche.

L'output osservato ha mostrato gli eventi `create_task | dynamic_task` e `execute_task | subagent`, con un task ID, seguiti dal risultato:

```text
TAB_TOOL_CALL_OK
```

**Esito:** confermato il round-trip di delega tramite dynamic task/subagent e la restituzione del risultato del comando innocuo. L'output visibile non identifica esplicitamente il nome dell'estensione shell invocata all'interno del subagente; pertanto questo test non viene registrato come prova isolata del tool `developer__shell`. Non valida altri strumenti, comandi, backend applicativi, streaming o l'intero ciclo di vita dei task.
