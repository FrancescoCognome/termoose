# Autenticazione del router storico su Termux

**Stato:** procedura di migrazione progettata sulla base dell'audit read-only del 30 novembre e delle catture dei wrapper fornite successivamente dall'utente. Non è stata applicata al dispositivo né verificata live.

## Obiettivo e perimetro

Attivare Bearer authentication sul router storico `~/kai-ecosystem/scripts/router.py` senza sostituirlo con `apps.router`, che non ha ancora parità di lifecycle con il runtime storico.

La stessa variabile `KAI_ROUTER_KEY` deve essere fornita al router e a Goose da un unico file locale protetto. Il token non deve comparire in script versionati, JSON, argomenti di processo, log o repository.

Endpoint:
- `GET /v1/models`: Bearer obbligatorio.
- `POST /v1/chat/completions`: Bearer obbligatorio, verificato **prima di leggere il body**.
- `GET /status`: resta pubblico per health check.
- `POST /route`: resta invariato nella patch minima, perché è un endpoint diagnostico interno e il server ascolta su loopback. Non considerarlo un endpoint autenticato; se in futuro viene esposto oltre loopback, va protetto o rimosso.

Questa protezione limita i chiamanti locali che non possiedono il token; non isola processi con lo stesso UID Termux, che possono potenzialmente leggere il file o l'ambiente dei processi.

## File locale condiviso

Percorso suggerito, esterno al checkout:

`$HOME/.config/kai-router/auth.env`

Contenuto, senza altri valori:

```sh
export KAI_ROUTER_KEY='INSERIRE_UN_TOKEN_CASUALE_DI_ALMENO_32_CARATTERI'
```

Crearlo con `umask 077` e applicare `chmod 600`. Il token deve essere casuale, ASCII, lungo almeno 32 caratteri e senza spazi. Non inserirlo in questo documento o in alcun file Git. Non riutilizzare il precedente valore placeholder `local`.

## Patch al router storico

Questa patch riguarda esclusivamente la copia live storica, non `apps/router/` e non l'artefatto congelato in `archive/recovered-2026-11-22/`.

1. Aggiungere `import hmac` agli import.
2. Aggiungere alla classe HTTP handler un controllo che:
   - legga il token atteso da `os.environ.get("KAI_ROUTER_KEY")`;
   - risponda `503 AUTH_UNAVAILABLE` se manca, è vuoto, non ASCII, contiene whitespace o è più corto di 32 caratteri;
   - legga l'header `Authorization`, accetti solo lo schema Bearer e confronti il token con `hmac.compare_digest`;
   - risponda `401 UNAUTHORIZED` per header assente o token errato;
   - non registri mai token o header Authorization nei log.
3. In `do_GET`, prima di produrre la risposta per `/v1/models`, richiedere l'autenticazione. Lasciare `/status` pubblico.
4. In `do_POST`, prima della prima lettura di `self.rfile`, richiedere l'autenticazione quando il path è `/v1/chat/completions`. In caso di rifiuto, chiudere la connessione HTTP (`Connection: close` e `self.close_connection = True`) perché il body della richiesta non è stato consumato.
5. Lasciare invariata la logica di routing, cloud, classifier e backend.

La funzione di controllo non deve chiamare il classifier, avviare backend o leggere il body. Per evitare ambiguità, la patch va applicata solo dopo aver verificato gli anchor sul file corrente e averne creato un backup; se un anchor non corrisponde, interrompere senza modifiche. Non applicare una sostituzione testuale approssimativa.

## Provider Goose e wrapper

Nel file `~/goose-xdg/goose/custom_providers/kai_router.json` impostare:

```json
"api_key_env": "KAI_ROUTER_KEY",
"requires_auth": true
```

I quattro wrapper acquisiti (`goose-local.sh`, `goose-hybrid.sh`, `goose-delegate.sh`, `goose-auto.sh`) devono smettere di assegnare individualmente `KAI_ROUTER_KEY=...`. All'inizio di ciascun wrapper, prima di `exec goose`, caricare il file condiviso e fallire se assente:

```sh
AUTH_FILE="$HOME/.config/kai-router/auth.env"
if [[ ! -r "$AUTH_FILE" ]]; then
  printf '%s\\n' "Credenziale Kai Router assente: $AUTH_FILE" >&2
  exit 1
fi
# Il file deve contenere soltanto l'assegnazione/export della credenziale.
set -a
. "$AUTH_FILE"
set +a
if [[ -z "${KAI_ROUTER_KEY:-}" ]]; then
  printf '%s\\n' "KAI_ROUTER_KEY non definita" >&2
  exit 1
fi
```

Mantenere inalterate le altre variabili e gli argomenti Goose di ciascun wrapper. Il wrapper `goose-delegate.sh` deve caricare la stessa credenziale anche se il provider principale è Groq, perché il subagente usa `kai_router`.

## Launcher router

Anche `router-start.sh` deve caricare lo stesso file prima di avviare Python e interrompersi se manca o se `KAI_ROUTER_KEY` non è definita. La variabile esportata sarà ereditata dal processo router. Conservare il comportamento cloud attuale in questa tranche: `KAI_CLOUD` resta default `1`. La decisione di modificare il default cloud è separata e non va accorpata all'autenticazione.

Non passare il token come argomento a `python`, `nohup` o `goose`. Non usare `set -x` nei wrapper o nel launcher.

## Verifiche richieste prima dell'attivazione

### Statiche/offline

- `python -m py_compile` sul router modificato.
- `bash -n` sui quattro wrapper e sul launcher.
- Test HTTP locali con fixture: /v1/models senza token → 401; token errato → 401; token corretto → 200; chat senza token → 401 prima della lettura body; token server assente/debole → 503; /status senza token → 200.
- Verificare che gli errori non includano token/header e che la connessione POST venga chiusa in caso di rifiuto.
- Controllare che nessun file con credenziali sia tracciato da Git.

### Device smoke, solo dopo autorizzazione esplicita

- Backup con hash del router, dei quattro wrapper, del launcher e del JSON provider.
- Applicare la patch e la configurazione; impostare permessi del file credenziale a 600.
- Avviare il router storico e verificare /status.
- Provare Goose attraverso ciascun wrapper necessario e verificare una richiesta autenticata.
- Provare che una richiesta senza token venga rifiutata e non avvii backend.
- Rollback: ripristinare i file dal backup e riavviare solo dopo un'autorizzazione separata.

Nessun test live, avvio/stop, generazione del token o modifica Termux è incluso nel lavoro repository.

## Evidenze e limiti

I quattro wrapper osservati passavano `KAI_ROUTER_KEY` direttamente nella riga di ambiente del comando `exec goose`; il provider XDG dichiarava già `api_key_env=KAI_ROUTER_KEY`, ma `requires_auth=false`. Il launcher storico avvia `scripts/router.py` con cloud predefinito attivo. Questi dettagli derivano dall'output fornito dall'utente; non sono una nuova ispezione live.

Il router mantenuto in `apps/router/` implementa già Bearer auth e richiede lo stesso nome di variabile, ma non sostituisce ancora il lifecycle del router storico. Questa procedura colma solo il gap di autenticazione del runtime storico; non rende il router una sandbox e non risolve gli altri rischi documentati.
