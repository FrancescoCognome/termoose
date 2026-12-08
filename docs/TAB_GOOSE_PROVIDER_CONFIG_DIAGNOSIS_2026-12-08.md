# TAB — diagnosi configurazione custom provider Goose

**Data:** 8 dicembre 2026  
**Ambito:** analisi statica del codice Termoose e del formato custom-provider Goose v1.60.2. Nessuna invocazione Goose o modifica runtime.

## Finding

Il broker costruiva un file custom-provider JSON senza il campo `display_name`:

- `coordination/worker/provider_broker.py` — `ProviderSessionBroker.provider_config()`
- `coordination/worker/goose_executor.py` — scrittura del file in `config/custom_providers/tab_session_broker.json`

La documentazione upstream Goose v1.60.2 mostra `display_name` come campo del formato declarative custom provider (`CUSTOM_DISTROS.md`, sezione “Declarative Provider”). La configurazione incompleta poteva quindi impedire il caricamento/registrazione del provider. In quel caso Goose avrebbe potuto terminare prima di inviare qualsiasi richiesta al broker, coerentemente con i contatori tutti a zero osservati nel secondo smoke.

**Confidenza:** ipotesi causale forte, non diagnosi runtime confermata. Non è stato raccolto né mostrato lo stderr di Goose; i dati osservati non provano che questo fosse l'unico errore.

## Correzione repository

- Aggiunto `display_name: "TAB session broker"` al JSON generato.
- Reso obbligatorio e validato lo stesso valore nel controllo allowlist della configurazione temporanea.
- Aggiornati i test del broker e i fixture del profilo isolato per usare il formato completo.

## Sicurezza e limiti

- Nessuna modifica al gate `GOOSE_EXECUTION_GATE_PASSED`, che resta `False`.
- Nessun task TAB, claim, publish o task remoto è stato eseguito.
- Nessun segreto, token, prompt o output è stato aggiunto a log o documentazione.
- Nessuno smoke è stato ripetuto. L'autorizzazione one-shot precedente resta consumata.
- La correzione è repository-only; richiede CI e review. Non autorizza deployment o invocazione sul dispositivo.

## Verifica successiva

Dopo review e CI, una nuova prova provider-backed richiederà una nuova autorizzazione esplicita one-shot. Se autorizzata, dovrà essere eseguita una sola volta e senza task reali. In caso di ulteriore errore, la prossima iterazione dovrà raccogliere una classificazione diagnostica locale e redatta dello stderr, non il testo grezzo, prima di qualsiasi nuovo tentativo.
