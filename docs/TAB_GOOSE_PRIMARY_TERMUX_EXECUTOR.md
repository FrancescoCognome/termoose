# TAB — executor Goose nel profilo Termux principale

**Stato: design e codice dormiente, non abilitato.** La PR #93 contiene il percorso one-shot per il profilo Android principale (UID applicativo 0), ma il gate di sicurezza resta aperto e il kill switch nel codice è chiuso.

## Ruolo previsto

Goose resta il braccio operativo di Termoose su Termux e l'esecutore materiale degli audit. Il profilo principale è il candidato operativo perché il bootstrap ufficiale Termux nel profilo Android secondario ID 10 non è risultato disponibile.

Questa scelta di collocazione non costituisce un'autorizzazione a eseguire task remoti. Non è stato dimostrato un confine OS per Goose: nello stesso UID il processo può raggiungere file, configurazioni, credenziali, processi e rete accessibili all'utente Termux. Non descrivere questa modalità come sandboxed.

## Gate e autorizzazioni

L'esecuzione TAB → Goose resta disabilitata finché:

1. `docs/TAB_GOOSE_SECURITY_GATE.md` non viene chiuso con evidenze e review;
2. il supervisore non concede un'autorizzazione one-shot separata, distinta dalla LocalPolicy;
3. l'eventuale accesso a servizi, rete, credenziali o dati non necessari non viene esplicitamente autorizzato.

La LocalPolicy esterna resta un ulteriore vincolo: `allow_goose_execution` è false per default e l'eventuale policy futura deve fissare `expected_android_user_id: 0`. La policy non può sostituire né il gate né l'autorizzazione del supervisore.

## Enforcement presente nel branch V1-AD

- `GOOSE_EXECUTION_GATE_PASSED = False` è un kill switch statico.
- CLI, API di esecuzione e preflight rifiutano prima di accedere al repository, leggere task, creare claim o avviare subprocess.
- Una policy locale permissiva e i flag CLI non possono superare il kill switch.
- Il percorso futuro richiederà anche due conferme one-shot: autorizzazione del supervisore e presa d'atto esplicita del rischio same-UID.
- Il codice non legge né inietta il token router condiviso `KAI_ROUTER_KEY` / `auth.env`.
- Pubblicazione, merge, deployment e modifiche runtime restano separati.

## Limiti

Workspace dedicata, prompt, branch Git, approval modes, timeout e limiti output non impediscono a Goose di accedere a risorse raggiungibili dallo stesso UID. Il process-group cleanup è best-effort, non un limite kernel. La configurazione Goose personale potrebbe contenere credenziali accessibili allo stesso UID: non è stata ispezionata né copiata.

## Stato operativo

- Codice executor: presente nella PR draft #93, ma hard-disabled.
- Test: sintetici; non provano il comportamento live di Goose o Termux.
- Gate: aperto.
- Autorizzazione one-shot per un test sintetico: registrata come concessa in PR #109 ma non utilizzata; non si estende automaticamente al metadata preflight o a task reali. Nessuna autorizzazione per task reali o deployment.
- Policy/estensioni Goose locali: non lette o modificate.
- Deployment e invocazioni reali: non eseguiti.

## Metadata-only CLI preflight — codice presente, non eseguito (5 dicembre 2026)

La PR draft #111 aggiunge un entrypoint separato per verificare soltanto la CLI del candidato ufficiale Goose AI v1.60.2 già presente in staging:

    python -m coordination.worker.goose_metadata_preflight --goose-bin <percorso-assoluto>

Il preflight:
- accetta esclusivamente il binario nel percorso esatto $HOME/goose-official-staging-v1.60.2-retry/payload/goose;
- ricontrolla tipo file, path, ownership, permessi, dimensione e SHA-256 2b55d8166292bdb5ffa2f389f9e6e2fc4d9fde903892ade060088906aad71761;
- usa il profilo temporaneo descritto in TAB_GOOSE_SECURITY_GATE.md, senza ereditare configurazioni/provider personali;
- ammette soltanto le argv ("--version",) e ("run", "--help");
- non apre repository Git, non legge task, non carica LocalPolicy, provider o prompt e non esegue un task.

**Confine importante:** il termine "metadata-only" descrive gli argomenti e l'assenza di task/provider; il comando avvia comunque il binario Goose. È quindi un'invocazione di Goose e non va eseguito finché il gate di sicurezza non è superato e il supervisore non ha dato l'autorizzazione separata richiesta. Non considerarlo un'eccezione al vincolo di non invocazione.

La PR #111 è open/draft/non-merged, base PR #106 (e19edbe552200836cc7a5ac6d2c7472db32e003c), head verificata ddbd9ff0249b330544cc1513dc8a79a06184fbf3. Push run #1012 e pull_request run #1013 sono entrambe success sulla head esatta. Nessun probe del binario è stato eseguito in CI o su Termux.

Il profilo temporaneo e la disabilitazione delle platform extensions **non costituiscono una sandbox OS**: stesso UID e rete restano raggiungibili secondo i permessi del processo. GOOSE_EXECUTION_GATE_PASSED = False resta invariato; task execution, deployment e modifiche al dispositivo restano bloccati.
