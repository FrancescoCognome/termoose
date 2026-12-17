# Autenticazione del router storico su Termux

**Stato:** migrazione applicata al runtime storico Termux il 1 dicembre 2026. La verifica HTTP e una richiesta end-to-end con il wrapper Goose locale sono riuscite. La copertura dei quattro wrapper non è completa: è stato provato end-to-end soltanto `goose-local.sh`. Questo documento distingue i risultati osservati dai controlli ancora da eseguire.

## Obiettivo e perimetro

Attivare Bearer authentication sul router storico `~/kai-ecosystem/scripts/router.py` senza sostituirlo con `apps.router`, che non ha ancora parità di lifecycle con il runtime storico.

La stessa variabile `KAI_ROUTER_KEY` è fornita al router e a Goose da un unico file locale protetto, esterno al checkout:

`$HOME/.config/kai-router/auth.env`

Il token non deve comparire in script versionati, JSON, argomenti di processo, log o repository.

Endpoint protetti e non protetti:
- `GET /v1/models`: Bearer obbligatorio.
- `POST /v1/chat/completions`: Bearer obbligatorio, verificato prima della lettura del body.
- `GET /status`: resta pubblico per health check.
- `POST /route`: resta invariato nella patch minima, perché è un endpoint diagnostico interno e il server ascolta su loopback. Non considerarlo un endpoint autenticato; se in futuro viene esposto oltre loopback, va protetto o rimosso.

Questa protezione limita i chiamanti locali che non possiedono il token; non isola processi con lo stesso UID Termux, che possono potenzialmente leggere il file o l'ambiente dei processi.

## Configurazione locale

Il file `$HOME/.config/kai-router/auth.env` contiene l'export di `KAI_ROUTER_KEY`; durante la migrazione è stato generato un token casuale di 64 caratteri esadecimali. Il valore non è stato mostrato né copiato nel repository.

Permessi osservati alla creazione:
- directory `~/.config/kai-router`: `0700`;
- file `auth.env`: `0600`.

Il file deve restare fuori dal checkout e non deve essere condiviso. Il router rifiuta configurazioni assenti o deboli (meno di 32 caratteri, non ASCII o con whitespace) con `503`; token assente o errato riceve `401`.

## Patch applicata al router storico

La patch è stata applicata esclusivamente alla copia live `~/kai-ecosystem/scripts/router.py`, non a `apps/router/` e non all'artefatto congelato in `archive/recovered-2026-11-22/`.

- aggiunto `import hmac`;
- aggiunto un controllo Bearer basato su `os.environ["KAI_ROUTER_KEY"]` e `hmac.compare_digest`;
- protetto `GET /v1/models`;
- protetto `POST .../chat/completions` prima della lettura di `self.rfile`;
- in caso di rifiuto POST, la risposta imposta `Connection: close` e chiude la connessione;
- lasciati invariati routing, cloud, classifier, backend, `/status` e `/route`.

Il backup preventivo di router, launcher, quattro wrapper e provider JSON è stato creato in `~/kai-ecosystem/backups/router-auth-migration/`; il controllo `sha256sum -c` ha confermato tutti e sette i file prima della patch. Il backup resta sul dispositivo e non è versionato.

## Provider Goose, wrapper e launcher

Nel file locale `~/goose-xdg/goose/custom_providers/kai_router.json`:
```json
{
  "api_key_env": "KAI_ROUTER_KEY",
  "requires_auth": true
}
```

I quattro wrapper `goose-local.sh`, `goose-hybrid.sh`, `goose-delegate.sh` e `goose-auto.sh` caricano il file condiviso prima di `exec goose`; le assegnazioni inline precedenti sono state rimosse. Anche `router-start.sh` carica la stessa credenziale prima di avviare il router. Il default cloud storico è rimasto invariato (`KAI_CLOUD=1`).

Durante il primo avvio è stato rilevato un difetto nell'ordine delle righe: il blocco di caricamento era stato anteposto allo shebang. Il launcher ha quindi emesso due errori `[[: not found`, pur proseguendo e avviando il router. È stato corretto lo shebang in prima posizione per il launcher e per tutti e quattro i wrapper; successivamente `bash -n` è passato su tutti e cinque gli script. Il launcher corretto non è stato riavviato dopo questa correzione: il test end-to-end seguente ha invece usato il wrapper locale corretto.

## Evidenze di verifica — 1 dicembre 2026

### Verifiche statiche

- `python3` ha analizzato il router modificato con `ast.parse`: sintassi valida.
- `bash -n` superato per `router-start.sh` e per i quattro wrapper, dopo la correzione degli shebang.
- il JSON provider è stato riletto: `name=kai_router`, `requires_auth=true`, `api_key_env=KAI_ROUTER_KEY`.
- verifica dei wrapper: nessuna assegnazione inline residua di `KAI_ROUTER_KEY`.

### Verifiche HTTP sul dispositivo

Il router storico è stato avviato su `127.0.0.1:8080`. I cinque controlli hanno dato gli status attesi:

| Caso | Atteso | Osservato |
|---|---:|---:|
| `GET /status` senza token | 200 | 200 |
| `GET /v1/models` senza token | 401 | 401 |
| `GET /v1/models` con token errato | 401 | 401 |
| `GET /v1/models` con token corretto | 200 | 200 |
| `POST /v1/chat/completions` senza token | 401 | 401 |

Il controllo del codice colloca l'autenticazione POST prima della lettura del body; il test HTTP ha verificato il rifiuto 401, ma non ha usato una fixture strumentata per misurare direttamente la mancata lettura del body.

### Richiesta end-to-end Goose

Con il wrapper corretto `goose-local.sh` è stato eseguito:

```sh
goose-local.sh run --no-session --quiet --max-turns 1 --text 'Rispondi esclusivamente con: OK'
```

Risultato effettivo: `OK`. Questo verifica il percorso Goose → provider XDG autenticato → router storico → risposta del modello. Non sono stati provati individualmente i wrapper hybrid, delegate e auto.

All'ultimo controllo `/status` ha restituito `cloud: true`, `d1: false` e tutti i backend locali inattivi. Il test Goose è riuscito comunque; lo stato idle dei backend era la fotografia precedente alla richiesta, non un errore.

## Verifiche ancora aperte

- provare separatamente `goose-hybrid.sh`, `goose-delegate.sh` e `goose-auto.sh`;
- riavviare il router con il launcher dopo la correzione dello shebang e verificare che il caricamento della credenziale funzioni anche nel percorso di avvio corretto;
- se serve una certificazione più forte del requisito “prima del body”, aggiungere un test strumentato che dimostri che il body non viene letto in caso di 401;
- testare esplicitamente la risposta `503` per token server assente/debole e verificare il comportamento di chiusura della connessione;
- valutare separatamente l'autenticazione o la rimozione di `POST /route` prima di qualsiasi esposizione oltre loopback.

## Rollback

Il backup verificato è disponibile sul dispositivo in `~/kai-ecosystem/backups/router-auth-migration/`. Il rollback deve ripristinare insieme router, launcher, quattro wrapper e provider JSON. Non eseguire rollback o riavvii automatici senza una decisione operativa esplicita.

## Limiti

Il router storico resta un runtime legacy con lifecycle dei processi distinto da quello mantenuto in `apps/router/`. Questa migrazione aggiunge autenticazione applicativa, non una sandbox: processi con lo stesso UID Termux possono potenzialmente leggere il file o l'ambiente del router. `POST /route` resta non autenticato e deve restare confinato al loopback. Nessun segreto, backup o file runtime è stato aggiunto a Git.
