# TAB — stato corrente e prossimo gate

**Verifica GitHub:** 8 dicembre 2026, repository `FrancescoCognome/termoose`.  
**Ambito:** stato delle PR e della CI; nessuna operazione su Termux/Android.

Questo riepilogo integra gli snapshot storici di [TAB integration readiness](TAB_INTEGRATION_READINESS.md). Non li sostituisce per le evidenze raccolte in date precedenti.

## Stato delle PR recenti

| PR | Ambito | Stato |
|---:|---|---|
| [#130](https://github.com/FrancescoCognome/termoose/pull/130) | Smoke sintetico provider-backed one-shot | Open, draft, non merged. Il tentativo autorizzato del dispositivo è terminato con exit code 1 dopo 365 ms; l'autorizzazione one-shot è consumata. |
| [#131](https://github.com/FrancescoCognome/termoose/pull/131) | Contatori diagnostici per le richieste al broker | Open, draft, non merged. Aggiunge contatori aggregati per POST chat, richieste accettate/rifiutate e POST su altri path. |
| [#132](https://github.com/FrancescoCognome/termoose/pull/132) | Diagnostica model discovery | Open, draft, non merged. Head verificata: `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`, stacked su #131. |
| [#133](https://github.com/FrancescoCognome/termoose/pull/133) | Priorità TAB-first | Open, draft, non merged. Head al controllo iniziale di questo aggiornamento: `897918bc198b5d0c0d3a40775d831e4c2e7a8d31`, base esatta #132. |

Nessuna delle quattro PR è stata approvata o integrata. Non sono state cambiate le basi e non è stata modificata `main`.

## Evidenza CI disponibile

- PR #132: GitHub Actions [run #47974799303](https://github.com/FrancescoCognome/termoose/actions/runs/47974799303), evento `push`, completed/success sulla head esatta `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`. Non risulta una run `pull_request` separata su quella head.
- PR #133: GitHub Actions [run #48027308907](https://github.com/FrancescoCognome/termoose/actions/runs/48027308907), evento `pull_request`, completed/success sulla head `897918bc198b5d0c0d3a40775d831e4c2e7a8d31`. Il job Static validation e tutti gli step, inclusi validator, router regression e TAB worker tests, sono completati con successo.
- Nessuna review submission o thread inline è stata restituita per #130–#133 al controllo.

La CI verifica il repository e i test sintetici eseguiti da GitHub Actions. Non dimostra il runtime Termux, non invoca Goose e non apre gate operativi.

## Interpretazione del tentativo provider-backed

Il tentativo one-shot ha restituito exit code 1 dopo 365 ms. Il broker della versione allora invocata ha registrato zero POST sul path chat, zero completion accettate, zero rifiuti e zero POST verso altri path. Quella versione non contava le GET: non si può quindi escludere una richiesta di model discovery o un altro GET, né identificare la causa interna dell'uscita.

La diagnostica aggiunta in #132 conta anche GET `/v1/models` e GET verso altri path in categorie finite, senza registrare header, token, body, prompt, output o URL arbitrari. Questa diagnostica non è stata ancora osservata durante un nuovo smoke sul dispositivo. Lo spegnimento notturno per batteria esaurita resta una spiegazione possibile, non verificata.

## Gate correnti

- `GOOSE_INVOCATION_GATE_PASSED = True` soltanto per il percorso ristretto metadata/synthetic smoke; serve una nuova autorizzazione one-shot e l'acknowledgement del rischio same-UID.
- L'autorizzazione one-shot precedente è consumata.
- `GOOSE_EXECUTION_GATE_PASSED = False`: nessun task TAB reale può essere eseguito.
- Il gate di pubblicazione resta separato; nessun merge, push a `main` o deployment è implicito.
- Nessun retry, nuova invocazione Goose, polling esecutivo o modifica runtime è autorizzato da questo riepilogo.

## Prossimo passaggio

Il prossimo passo che richiede l'intervento del supervisore è una nuova autorizzazione esplicita, limitata a un singolo smoke sintetico provider-backed sul Termux principale, con la diagnostica #132 e senza task reali. Prima di tale autorizzazione non eseguire il wrapper, non interrogare il backend per conto dell'utente e non avviare processi sul dispositivo.

Dopo l'eventuale autorizzazione, il risultato va registrato con i contatori nuovi. Se il tentativo fallisce, fermarsi e diagnosticare l'evidenza raccolta: nessun retry automatico. Solo uno smoke riuscito e ripetibile consente di passare alla verifica end-to-end sintetica TAB; non apre da solo il gate dei task reali.

## Attività repository-only completate in questo aggiornamento

- Allineati README e indice documentale, rimuovendo riferimenti a PR obsolete come se fossero lo stato corrente.
- Aggiunto questo riepilogo live e registrato nel manifest.
- Nessuna modifica al codice runtime, ai gate, alle PR precedenti o alla base della PR #133.
