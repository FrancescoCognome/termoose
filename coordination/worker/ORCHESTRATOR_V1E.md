# TAB V1-E — local policy and planning foundation

**Stato:** fondazione V1-E implementata su branch di sviluppo: policy locale protetta, planning, intake one-shot e claim esplicito. Non esegue task e non è un worker da installare su Termux.

## Confine di fiducia

policy.py definisce un oggetto LocalPolicy immutabile che deve essere costruito dal chiamante locale fidato. Non legge policy dal task, dall'inbox Git o da file presenti nel repository remoto. Il task è validato separatamente da V1-B e può soltanto restringere le capacità locali.

- I controlli richiesti dal task devono essere un sottoinsieme dell'allowlist locale.
- La policy locale definisce uno o più required_checks obbligatori; il task non può sopprimerli omettendoli da requested_checks.
- Un path modificato deve soddisfare contemporaneamente almeno un pattern LocalPolicy.allowed_include e almeno un pattern task.scope.include.
- Un path è rifiutato se corrisponde a una esclusione locale o remota.
- Numero di file, durata massima e output massimo provengono soltanto dalla policy locale.
- Il piano conserva l'hash SHA-256 del task e l'identificativo della policy per correlazione e audit.

## API

plan_task(task, task_sha256=..., policy=...) restituisce un ExecutionPlan deterministico. validate_changed_paths(...) richiede nuovamente lo stesso SHA-256 del task e applica la congiunzione degli scope su path concreti prima di qualunque futura fase di staging/pubblicazione. Piano, task, hash e policy devono corrispondere; un task mutato dopo la pianificazione viene rifiutato.

Il loader load_local_policy accetta un percorso assoluto esterno al checkout. Richiede un file regolare non symlink, di proprietà dell'UID corrente, non scrivibile da gruppo/altri, aperto con O_NOFOLLOW e limitato a 16 KiB. Rifiuta JSON non UTF-8, chiavi duplicate, proprietà sconosciute e limiti di tipo errato. La policy viene così caricata da una sorgente locale esplicita, non dal task né dal repository remoto.

## Stato volutamente non operativo

Il piano dichiara sempre:

- execution=not-performed
- goose=not-invoked
- publication=not-authorized
- polling=not-started

lifecycle.py collega il fetch one-shot di V1-C alla policy locale e consente un claim esplicito solo dopo la pianificazione. Il claim viene vincolato allo stesso SHA-256 del task: se il task cambia tra planning e claim, GitTransport rifiuta l'operazione. Lo stato locale minimale viene scritto sotto .git/tab-state con directory privata 0700; stato già esistente blocca un secondo claim e richiede recovery manuale. Un esito remoto incerto non viene ritentato automaticamente.

La CLI orchestrator_cli.py espone plan e il successivo lifecycle prepare. Il vecchio comando claim-only è stato disabilitato dopo V1-K: creava una prenotazione remota permanente senza workspace e non esisteva un percorso per completare quella preparazione. plan legge l'inbox e produce ready-to-claim/blocked; prepare applica la policy, acquisisce il claim e materializza workspace e stato. Nessun comando avvia un runner, Goose, polling o pubblicazione.

## Verifiche

Le suite tests/coordination/test_orchestrator.py, test_policy_store.py e test_lifecycle.py coprono allowlist dei controlli, hash task, scope AND locale/remoto, esclusioni, limiti, mutazione task, policy mismatch, ownership/perms, symlink, path nel checkout, dimensione, UTF-8, chiavi duplicate, plan senza claim, claim esplicito, persistenza stato, blocco di stato preesistente e metadati Git non sicuri. La suite Git adapter verifica anche il rifiuto del claim se il task cambia dopo il planning. La CI sulla head della PR è il gate per il risultato effettivo; non dichiarare i test superati prima del completamento della run.

## Passi successivi

1. Integrare una state machine orchestrata persistente con recovery esclusivamente supervisionato.
2. Implementare workspace dedicato e runner argv-only con comandi nominati e allowlist fissa; nessuna shell generica.
3. Aggiungere scanner segreti dedicato, limiti effettivi di timeout/output e report.
4. Integrare la pubblicazione draft soltanto dopo tutte le verifiche.
5. Aggiungere test sintetici avversariali end-to-end e, separatamente, test read-only su checkout sacrificabile Termux.

Goose resta assente e hard-disabled. Nessun polling, merge, push a main, deployment o modifica runtime.

## CLI one-shot

Dalla root del repository, con checkout dedicato e policy locale assoluta esterna al checkout:

    python -m coordination.worker.orchestrator_cli --repo /path/to/checkout --policy /absolute/path/to/tab-policy.json plan
    python -m coordination.worker.orchestrator_cli --repo /path/to/checkout --policy /absolute/path/to/tab-policy.json prepare TAB-YYYYMMDD-NNN

Il comando plan non crea claim. Il comando prepare effettua l'acquisizione esplicita, crea la snapshot workspace e registra lo stato locale; non esegue task o Goose. Un claim preesistente o uno stato locale già presente bloccano l'operazione. Le API interne claim_task restano primitive del lifecycle, non un comando operativo standalone.
