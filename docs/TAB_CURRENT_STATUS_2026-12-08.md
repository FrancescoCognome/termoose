# TAB — stato corrente e prossimo gate

**Verifica GitHub:** 8 dicembre 2026, repository `FrancescoCognome/termoose`.  
**Ambito:** stato delle PR e della CI; nessuna operazione su Termux/Android.

Questo riepilogo integra gli snapshot storici di [TAB integration readiness](TAB_INTEGRATION_READINESS.md). Non li sostituisce per le evidenze raccolte in date precedenti.

## Stato delle PR recenti

| PR | Ambito | Stato |
|---:|---|---|
| [#130](https://github.com/FrancescoCognome/termoose/pull/130) | Smoke sintetico provider-backed one-shot | Open, draft, non merged. Il primo tentativo sul dispositivo è terminato con exit code 1 dopo 365 ms; autorizzazione consumata. |
| [#131](https://github.com/FrancescoCognome/termoose/pull/131) | Contatori diagnostici per le richieste al broker | Open, draft, non merged. Aggiunge contatori aggregati per POST chat, richieste accettate/rifiutate e POST su altri path. |
| [#132](https://github.com/FrancescoCognome/termoose/pull/132) | Diagnostica model discovery | Open, draft, non merged. Head verificata in precedenza: `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`, stacked su #131. |
| [#133](https://github.com/FrancescoCognome/termoose/pull/133) | Priorità TAB-first | Open, draft, non merged; questo aggiornamento viene aggiunto al relativo branch senza cambiare la base. |
| [#134](https://github.com/FrancescoCognome/termoose/pull/134) | Correzione configurazione custom provider Goose | Open, draft, non merged; fix repository-only stacked su #132, CI da verificare. |

Nessuna delle quattro PR è stata approvata o integrata. Non sono state cambiate le basi e non è stata modificata `main`.

## Evidenza CI disponibile

- PR #132: GitHub Actions [run #47974799303](https://github.com/FrancescoCognome/termoose/actions/runs/47974799303), evento `push`, completed/success sulla head esatta `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`. Non risulta una run `pull_request` separata su quella head.
- PR #133: GitHub Actions [run #48035722705](https://github.com/FrancescoCognome/termoose/actions/runs/48035722705), completed/success sulla head `c50f29a4ec3e248ee4ea39e5dfc69e9f89030936`. Tutti i job/step, inclusi manifest/schema/link/source validation, router regression e TAB worker tests, sono completati con successo.
- Nessuna review submission o thread inline è stata restituita per #130–#133 al controllo precedente.

La CI verifica il repository e i test sintetici eseguiti da GitHub Actions. Non dimostra il runtime Termux, non invoca Goose e non apre gate operativi.

## Evidenza dei tentativi provider-backed

1. **Primo tentativo:** Goose exit code 1 dopo 365 ms. Il broker della versione allora invocata ha registrato zero POST chat, zero completion accettate, zero rifiuti e zero POST verso altri path. Quella versione non contava le GET: non si poteva escludere una richiesta di model discovery o un altro GET.
2. **Secondo tentativo, con diagnostica #132:** Goose exit code 1 dopo 144 ms. Contatori broker: `completion_attempts=0`, `completion_requests=0`, `completion_rejections={}`, `model_list_attempts=0`, `model_list_requests=0`, `model_list_rejections={}`, `other_get_routes=0`, `other_post_routes=0`. Quindi non risulta alcuna richiesta ricevuta dal broker: Goose si è arrestato prima di raggiungerlo. Il risultato non dimostra un problema del backend LFM2.5 e non identifica la causa interna dell'uscita.
3. Il backend locale era stato verificato dall'utente immediatamente prima del secondo tentativo: porta 8087 HTTP 200 e porta 8097 HTTP 200; la variabile `KAI_ROUTER_KEY` risultava presente nell'ambiente del comando. Questi controlli di preflight non identificano la causa dell'uscita di Goose.

La diagnostica #132 conta GET `/v1/models` e GET verso altri path in categorie finite, senza registrare header, token, body, prompt, output o URL arbitrari. Lo spegnimento notturno per batteria esaurita resta una spiegazione possibile per il primo tentativo, non verificata; non va estesa come causa accertata del secondo.

## Gate correnti

- L'autorizzazione one-shot per il secondo smoke sintetico è stata utilizzata ed è consumata, indipendentemente dall'esito.
- Non è autorizzato alcun retry o nuova invocazione Goose senza un nuovo consenso esplicito.
- `GOOSE_EXECUTION_GATE_PASSED = False`: nessun task TAB reale può essere eseguito.
- Il gate di pubblicazione resta separato; nessun merge, push a `main` o deployment è implicito.
- Nessun polling esecutivo o modifica runtime è autorizzato da questo riepilogo.

## Diagnosi statica e correzione proposta

Il confronto del provider JSON generato da `ProviderSessionBroker.provider_config()` con il formato custom-provider ufficiale Goose v1.60.2 ha individuato un campo omesso: `display_name`. Il formato upstream lo include; la sua assenza può impedire il caricamento/registrazione di `tab_session_broker`, spiegando un'uscita anticipata con zero richieste al broker. È un'ipotesi causale forte, non una diagnosi runtime confermata: lo stderr del secondo tentativo non è stato raccolto.

La correzione repository-only è nella [PR #134](https://github.com/FrancescoCognome/termoose/pull/134): aggiunge `display_name`, lo valida nella allowlist e aggiorna i test/fixture. La CI sulla head #134 è ancora da verificare. Dettagli: [diagnosi provider](https://github.com/FrancescoCognome/termoose/blob/fix/tab-goose-custom-provider-config-20261208/docs/TAB_GOOSE_PROVIDER_CONFIG_DIAGNOSIS_2026-12-08.md) (file nella PR #134).

## Prossimo passaggio

Attendere CI e review della #134. Non eseguire altri smoke, non interrogare il backend per conto dell'utente e non avviare processi sul dispositivo. Qualsiasi ulteriore invocazione richiede un nuovo consenso one-shot.

Anche uno smoke riuscito e ripetibile consentirebbe soltanto di passare alla verifica end-to-end sintetica TAB; non aprirebbe da solo il gate dei task reali.

## Attività repository-only

- Allineati README e indice documentale, rimuovendo riferimenti a PR obsolete come se fossero lo stato corrente.
- Aggiunto questo riepilogo live e registrato nel manifest.
- Registrato il secondo esito provider-backed con i soli contatori aggregati non sensibili.
- La correzione provider-only è proposta separatamente nella PR #134; nessun codice runtime è stato eseguito sul dispositivo.
- Nessuna modifica ai gate, alle basi delle PR o a `main`.
