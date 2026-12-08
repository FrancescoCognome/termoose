# TAB — stato corrente e prossimo gate

**Verifica GitHub:** 8 dicembre 2026, repository `FrancescoCognome/termoose`.  
**Ambito:** stato delle PR e della CI; nessuna operazione su Termux/Android oltre agli smoke sintetici one-shot descritti sotto.

Questo riepilogo integra gli snapshot storici di [TAB integration readiness](TAB_INTEGRATION_READINESS.md). Non li sostituisce per le evidenze raccolte in date precedenti.

## Stato delle PR recenti

| PR | Ambito | Stato |
|---:|---|---|
| [#130](https://github.com/FrancescoCognome/termoose/pull/130) | Smoke sintetico provider-backed one-shot | Open, draft, non merged. Primo tentativo sul dispositivo: exit code 1 dopo 365 ms. |
| [#131](https://github.com/FrancescoCognome/termoose/pull/131) | Contatori diagnostici broker | Open, draft, non merged. Contatori aggregati per richieste POST chat e rifiuti. |
| [#132](https://github.com/FrancescoCognome/termoose/pull/132) | Diagnostica model discovery | Open, draft, non merged. Base della correzione provider #134. |
| [#133](https://github.com/FrancescoCognome/termoose/pull/133) | Priorità TAB-first | Open, draft, non merged. Questo documento è aggiornato sul relativo branch. |
| [#134](https://github.com/FrancescoCognome/termoose/pull/134) | Correzione configurazione custom provider Goose e diagnostica completion | Open, draft, non merged; fix repository-only stacked su #132. |

Tutte le PR sopra restano non approvate e non integrate. Le basi sono invariate; `main` non è stata modificata.

## Evidenza CI disponibile

- PR #132: GitHub Actions [run #47974799303](https://github.com/FrancescoCognome/termoose/actions/runs/47974799303), evento `push`, completed/success sulla head `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`. Non risulta una run `pull_request` separata su quella head.
- PR #133: GitHub Actions [run #48047449744](https://github.com/FrancescoCognome/termoose/actions/runs/48047449744), completed/success sulla head `bc89eafea00892089ed2880d038bb96e3461d313`. La run `pull_request` #48049377737 sulla head successiva `3974cff005b68b8c93730d2cfe0e8faf09e9e6a4` era ancora in corso all'ultimo controllo; la documentazione è stata successivamente aggiornata.
- PR #134: GitHub Actions [run #48050487889](https://github.com/FrancescoCognome/termoose/actions/runs/48050487889), evento `pull_request`, completed/success sulla head di codice `defcf0eb88d2541c510b08c51a5e1b3b56d72c5a`. Validazione statica, router regression e tutti i 256 test TAB worker sono passati. La head successiva aggiunge solo la registrazione documentale dell'esito smoke.
- Nessuna review submission o thread inline è stata restituita per #132, #133 o #134 all'ultimo controllo.

La CI verifica il repository e i test sintetici eseguiti da GitHub Actions. Non dimostra il runtime Termux, non invoca Goose e non apre gate operativi.

## Evidenza dei tentativi provider-backed

1. **Primo tentativo:** Goose exit code 1 dopo 365 ms. Il broker della versione allora invocata ha registrato zero POST chat, zero completion accettate, zero rifiuti e zero POST verso altri path. Quella versione non contava le GET: non si poteva escludere una richiesta di model discovery o un altro GET.
2. **Secondo tentativo, con diagnostica #132:** Goose exit code 1 dopo 144 ms. Contatori broker: `completion_attempts=0`, `completion_requests=0`, `completion_rejections={}`, `model_list_attempts=0`, `model_list_requests=0`, `model_list_rejections={}`, `other_get_routes=0`, `other_post_routes=0`. Non risulta alcuna richiesta ricevuta dal broker: Goose si è arrestato prima di raggiungerlo. Il risultato non dimostra un problema del backend LFM2.5 e non identifica la causa interna dell'uscita.
3. Il backend locale era stato verificato dall'utente immediatamente prima del secondo tentativo: porta 8087 HTTP 200 e porta 8097 HTTP 200; la variabile `KAI_ROUTER_KEY` risultava presente nell'ambiente del comando. Questi controlli di preflight non identificano la causa dell'uscita di Goose.
4. **Terzo tentativo, dopo la correzione `display_name` in #134:** Goose è stato invocato, ma lo smoke è fallito: 4 completion requests invece di esattamente una; 1 model discovery; nessun rifiuto broker; altri GET/POST 0/0. Goose exit code 1, elapsed 6733 ms. Le nuove metriche non erano ancora disponibili.
5. **Quarto e ultimo smoke autorizzato, con diagnostica upstream:** dopo il checkout della revisione `defcf0eb88d2541c510b08c51a5e1b3b56d72c5a`, Goose ha effettuato 1/1 model discovery e 4/4 completion. Tutte le quattro completion hanno avuto esito upstream `http_5xx`; non vi sono stati rifiuti broker né altri route GET/POST. Goose exit code 1, elapsed 7316 ms; output aggregato 634 byte, SHA-256 `ecfbe8b5fb7475183bd80223358934de07b6969b191187a7e5ae182d796434dc`. Le quattro richieste avevano forma anonima identica: 2 messaggi (1 system, 1 user), 1 tool dichiarato, 0 assistant tool calls, `tool_choice_kind=string`, `stream=absent_or_other`.

L'ultimo risultato dimostra che la model discovery è riuscita e che tutte e quattro le completion hanno ricevuto una classificazione upstream HTTP 5xx. Non identifica la causa specifica degli errori 5xx, né stabilisce se le richieste siano retry o chiamate distinte del ciclo agente. Non sono stati registrati contenuti dei messaggi, definizioni dei tool, token, header, URL arbitrari, corpi upstream o stdout/stderr grezzi.

La diagnostica #132 conta GET `/v1/models` e GET verso altri path in categorie finite. La diagnostica #134 aggiunge classi finite degli esiti upstream, forme anonime delle richieste e fingerprint/byte count dell'output Goose nei soli messaggi di errore. Lo spegnimento notturno per batteria esaurita resta una spiegazione possibile per il primo tentativo, non verificata; non va estesa come causa accertata degli altri tentativi.

## Gate correnti

- L'autorizzazione one-shot per l'ultimo smoke sintetico è stata utilizzata ed è **consumata**. Nessun retry o nuova invocazione Goose è autorizzato senza un nuovo consenso esplicito.
- `GOOSE_EXECUTION_GATE_PASSED = False`: nessun task TAB reale può essere eseguito.
- Il gate di pubblicazione resta separato; nessun merge, push a `main` o deployment è implicito.
- Nessun polling esecutivo o modifica runtime è autorizzato da questo riepilogo.

## Diagnosi statica e correzione proposta

Il confronto del provider JSON generato da `ProviderSessionBroker.provider_config()` con il formato custom-provider ufficiale Goose v1.60.2 ha individuato un campo omesso: `display_name`. Il formato upstream lo include; la sua assenza poteva impedire il caricamento/registrazione di `tab_session_broker`, spiegando un'uscita anticipata con zero richieste al broker. Era un'ipotesi causale forte, non una diagnosi runtime confermata: lo stderr del secondo tentativo non è stato raccolto.

La correzione repository-only è nella [PR #134](https://github.com/FrancescoCognome/termoose/pull/134): aggiunge `display_name`, lo valida nella allowlist e aggiorna test/fixture. La PR include inoltre contatori aggregati privacy-safe per gli esiti upstream e le forme delle richieste completion, oltre a un fingerprint SHA-256 dell'output Goose nei soli messaggi di errore. La CI sulla head di codice `defcf0e...` è superata (run #48050487889).

L'ultimo smoke sposta il punto osservato del problema: model discovery è riuscita, mentre tutte e quattro le completion hanno ricevuto HTTP 5xx dal percorso upstream. È un'evidenza del fallimento del percorso di completion, non una diagnosi della causa del 5xx. Dettagli: [diagnosi provider](https://github.com/FrancescoCognome/termoose/blob/fix/tab-goose-custom-provider-config-20261208/docs/TAB_GOOSE_PROVIDER_CONFIG_DIAGNOSIS_2026-12-08.md).

## Prossimo passaggio

Non eseguire altri smoke, non interrogare il backend per conto dell'utente e non avviare processi sul dispositivo. Procedere esclusivamente con analisi repository-side dei percorsi di costruzione, inoltro e classificazione delle risposte HTTP 5xx, usando test e fixture sintetici. Qualsiasi futura invocazione sul dispositivo richiede una nuova autorizzazione esplicita.

Anche uno smoke riuscito e ripetibile consentirebbe soltanto di passare alla verifica end-to-end sintetica TAB; non aprirebbe da solo il gate dei task reali.

## Attività repository-only

- Allineati README e indice documentale, rimuovendo riferimenti a PR obsolete come se fossero lo stato corrente.
- Aggiornato questo riepilogo con gli esiti CI e con la nuova evidenza del quarto smoke.
- Registrato il nuovo esito provider-backed con i soli contatori aggregati non sensibili.
- La correzione provider-only e la diagnostica sono proposte separatamente nella PR #134; nessun codice runtime è stato eseguito sul dispositivo oltre agli smoke sintetici autorizzati.
- Nessuna modifica ai gate, alle basi delle PR o a `main`.


## Follow-up diagnostica upstream HTTP 5xx — 8 dicembre 2026

La PR draft [#135](https://github.com/FrancescoCognome/termoose/pull/135), stacked sulla PR #134, aggiunge una classificazione diagnostica privacy-safe:
- status HTTP esatto per le risposte di errore (400–599);
- codice `error.code` solo per envelope Termoose riconosciuti e codici inclusi in allowlist chiusa;
- nessun messaggio upstream, corpo grezzo, header, token o codice arbitrario conservato o inoltrato a Goose.

La motivazione è che il precedente smoke ha prodotto quattro esiti `http_5xx`, mentre il broker non distingueva i codici di errore già emessi dal router, come `BACKEND_UNAVAILABLE`, `UPSTREAM_FAILURE` e `INVALID_UPSTREAM_RESPONSE`. Il nuovo test usa un fake router e non interroga il backend reale.

La CI push [run #48053011133](https://github.com/FrancescoCognome/termoose/actions/runs/48053011133) è in corso sulla head `2746ac6067c090a08798532249c427db8c26e1ac`. La modifica è repository-only: nessun nuovo smoke, invocazione Goose, retry o task. L'autorizzazione one-shot precedente resta consumata e `GOOSE_EXECUTION_GATE_PASSED = False`.


### Follow-up: route del provider smoke — PR #136

L'analisi statica ha rilevato che Goose invia una richiesta con un tool dichiarato e `plan_route()` instrada ogni richiesta con `tools` non vuoto verso `coding`. La configurazione predefinita usa 8086 per `coding`, mentre il preflight dello smoke controlla soltanto `chat` su 8087. Il controllo positivo di 8087 quindi non garantiva la readiness del backend selezionato.

La PR draft [#136](https://github.com/FrancescoCognome/termoose/pull/136), stacked su #135, introduce un alias limitato alla configurazione del provider smoke: `coding` usa lo stesso endpoint chat 8087 già verificato dal preflight. Le route e i default di produzione non cambiano. È una spiegazione statica plausibile dei 5xx, non una causa runtime provata; i tentativi precedenti non hanno registrato l'identità del backend né il codice upstream.

CI push [run #48053416636](https://github.com/FrancescoCognome/termoose/actions/runs/48053416636) e pull_request [run #48053442269](https://github.com/FrancescoCognome/termoose/actions/runs/48053442269) completate con successo sulla head `7040a410f53995fad6cea3862321b3d22d63dbb3`; static validation, router regressions e tutti i 256 TAB worker tests sono passati. La CI della PR #135 è superata: push [#48053011133](https://github.com/FrancescoCognome/termoose/actions/runs/48053011133) e pull_request [#48053020545](https://github.com/FrancescoCognome/termoose/actions/runs/48053020545), entrambi success. Nessun nuovo smoke o invocazione Goose è stato eseguito.
