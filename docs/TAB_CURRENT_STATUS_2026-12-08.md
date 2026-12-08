# TAB — stato corrente e prossimo gate

**Verifica GitHub:** 8 dicembre 2026, repository `FrancescoCognome/termoose`.  
**Ambito:** stato delle PR e della CI; nessuna operazione su Termux/Android oltre allo smoke sintetico one-shot descritto sotto.

Questo riepilogo integra gli snapshot storici di [TAB integration readiness](TAB_INTEGRATION_READINESS.md). Non li sostituisce per le evidenze raccolte in date precedenti.

## Stato delle PR recenti

| PR | Ambito | Stato |
|---:|---|---|
| [#130](https://github.com/FrancescoCognome/termoose/pull/130) | Smoke sintetico provider-backed one-shot | Open, draft, non merged. Primo tentativo sul dispositivo: exit code 1 dopo 365 ms. |
| [#131](https://github.com/FrancescoCognome/termoose/pull/131) | Contatori diagnostici broker | Open, draft, non merged. Contatori aggregati per richieste POST chat e rifiuti. |
| [#132](https://github.com/FrancescoCognome/termoose/pull/132) | Diagnostica model discovery | Open, draft, non merged. Base della correzione provider #134. |
| [#133](https://github.com/FrancescoCognome/termoose/pull/133) | Priorità TAB-first | Open, draft, non merged. Questo documento è aggiornato sul relativo branch. |
| [#134](https://github.com/FrancescoCognome/termoose/pull/134) | Correzione configurazione custom provider Goose | Open, draft, non merged; fix repository-only stacked su #132. |

Tutte le PR sopra restano non approvate e non integrate. Le basi sono invariate; `main` non è stata modificata.

## Evidenza CI disponibile

- PR #132: GitHub Actions [run #47974799303](https://github.com/FrancescoCognome/termoose/actions/runs/47974799303), evento `push`, completed/success sulla head `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`. Non risulta una run `pull_request` separata su quella head.
- PR #133: GitHub Actions [run #48047449744](https://github.com/FrancescoCognome/termoose/actions/runs/48047449744), completed/success sulla head `bc89eafea00892089ed2880d038bb96e3461d313`. La run `pull_request` #48049377737 sulla head successiva `3974cff005b68b8c93730d2cfe0e8faf09e9e6a4` era ancora in corso all'ultimo controllo.
- PR #134: GitHub Actions [run #48050487889](https://github.com/FrancescoCognome/termoose/actions/runs/48050487889), evento `pull_request`, completed/success sulla head `defcf0eb88d2541c510b08c51a5e1b3b56d72c5a`. Validazione statica, router regression e tutti i 256 test TAB worker sono passati. La run precedente #48049280455 era anch'essa success sulla head `53372ed095387654d45b49bc6ac7425223417c6d`.
- Nessuna review submission o thread inline è stata restituita per #132, #133 o #134 all'ultimo controllo.

La CI verifica il repository e i test sintetici eseguiti da GitHub Actions. Non dimostra il runtime Termux, non invoca Goose e non apre gate operativi.

## Evidenza dei tentativi provider-backed

1. **Primo tentativo:** Goose exit code 1 dopo 365 ms. Il broker della versione allora invocata ha registrato zero POST chat, zero completion accettate, zero rifiuti e zero POST verso altri path. Quella versione non contava le GET: non si poteva escludere una richiesta di model discovery o un altro GET.
2. **Secondo tentativo, con diagnostica #132:** Goose exit code 1 dopo 144 ms. Contatori broker: `completion_attempts=0`, `completion_requests=0`, `completion_rejections={}`, `model_list_attempts=0`, `model_list_requests=0`, `model_list_rejections={}`, `other_get_routes=0`, `other_post_routes=0`. Non risulta alcuna richiesta ricevuta dal broker: Goose si è arrestato prima di raggiungerlo. Il risultato non dimostra un problema del backend LFM2.5 e non identifica la causa interna dell'uscita.
3. Il backend locale era stato verificato dall'utente immediatamente prima del secondo tentativo: porta 8087 HTTP 200 e porta 8097 HTTP 200; la variabile `KAI_ROUTER_KEY` risultava presente nell'ambiente del comando. Questi controlli di preflight non identificano la causa dell'uscita di Goose.
4. **Terzo tentativo, dopo la correzione `display_name` in #134:** l'utente ha autorizzato un singolo smoke sintetico. Goose è stato invocato, ma lo smoke è fallito perché il broker ha contato **4 completion requests** anziché esattamente una. Contatori: `completion_attempts=4`, `completion_requests=4`, `completion_rejections={}`, `model_list_attempts=1`, `model_list_requests=1`, `model_list_rejections={}`, `other_get_routes=0`, `other_post_routes=0`. Goose exit code 1, elapsed 6733 ms. Le richieste non sono state rifiutate; i contatori non stabiliscono perché Goose abbia effettuato quattro completion.

La diagnostica #132 conta GET `/v1/models` e GET verso altri path in categorie finite, senza registrare header, token, body, prompt, output o URL arbitrari. Lo spegnimento notturno per batteria esaurita resta una spiegazione possibile per il primo tentativo, non verificata; non va estesa come causa accertata degli altri tentativi.

## Gate correnti

- L'autorizzazione one-shot per il terzo smoke sintetico è stata utilizzata ed è **consumata**. Nessun retry o nuova invocazione Goose è autorizzato senza un nuovo consenso esplicito.
- `GOOSE_EXECUTION_GATE_PASSED = False`: nessun task TAB reale può essere eseguito.
- Il gate di pubblicazione resta separato; nessun merge, push a `main` o deployment è implicito.
- Nessun polling esecutivo o modifica runtime è autorizzato da questo riepilogo.

## Diagnosi statica e correzione proposta

Il confronto del provider JSON generato da `ProviderSessionBroker.provider_config()` con il formato custom-provider ufficiale Goose v1.60.2 ha individuato un campo omesso: `display_name`. Il formato upstream lo include; la sua assenza può impedire il caricamento/registrazione di `tab_session_broker`, spiegando un'uscita anticipata con zero richieste al broker. È un'ipotesi causale forte, non una diagnosi runtime confermata: lo stderr del secondo tentativo non è stato raccolto.

La correzione repository-only è nella [PR #134](https://github.com/FrancescoCognome/termoose/pull/134): aggiunge `display_name`, lo valida nella allowlist e aggiorna test/fixture. La PR include inoltre contatori aggregati e privacy-safe per gli esiti upstream e le forme delle richieste completion, oltre a un fingerprint SHA-256 dell'output Goose nei soli messaggi di errore. La CI sulla head `defcf0e...` è superata (run #48050487889). Dettagli: [diagnosi provider](https://github.com/FrancescoCognome/termoose/blob/fix/tab-goose-custom-provider-config-20261208/docs/TAB_GOOSE_PROVIDER_CONFIG_DIAGNOSIS_2026-12-08.md).

## Prossimo passaggio

Non eseguire altri smoke, non interrogare il backend per conto dell'utente e non avviare processi sul dispositivo. Prima di ogni nuova autorizzazione, analizzare repository-side il motivo delle quattro completion e definire una diagnostica che non esponga stderr grezzo o contenuti sensibili. Le PR restano draft e richiedono review umana.

Anche uno smoke riuscito e ripetibile consentirebbe soltanto di passare alla verifica end-to-end sintetica TAB; non aprirebbe da solo il gate dei task reali.

## Attività repository-only

- Allineati README e indice documentale, rimuovendo riferimenti a PR obsolete come se fossero lo stato corrente.
- Aggiornato questo riepilogo con gli esiti CI e con la nuova evidenza del terzo smoke.
- Registrato il terzo esito provider-backed con i soli contatori aggregati non sensibili.
- La correzione provider-only è proposta separatamente nella PR #134; nessun codice runtime è stato eseguito sul dispositivo oltre allo smoke one-shot autorizzato.
- Nessuna modifica ai gate, alle basi delle PR o a `main`.
