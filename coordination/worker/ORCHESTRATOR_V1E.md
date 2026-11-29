# TAB V1-E — local policy and planning foundation

**Stato:** prima tranche implementata su branch di sviluppo; pianificazione soltanto. Non è un orchestratore operativo e non va installata su Termux.

## Confine di fiducia

policy.py definisce un oggetto LocalPolicy immutabile che deve essere costruito dal chiamante locale fidato. Non legge policy dal task, dall'inbox Git o da file presenti nel repository remoto. Il task è validato separatamente da V1-B e può soltanto restringere le capacità locali.

- I controlli richiesti dal task devono essere un sottoinsieme dell'allowlist locale.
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

Non esistono runner, workspace manager, polling, claim automatico, retry o provider di pubblicazione in questo modulo. La creazione di un piano non autorizza alcuna esecuzione. Il Git adapter V1-C resta una CLI separata e non viene invocato da questo planner.

## Verifiche

Le suite tests/coordination/test_orchestrator.py e test_policy_store.py coprono allowlist dei controlli, hash task, scope AND locale/remoto, esclusioni, limiti, mutazione task, policy mismatch, ownership/perms, symlink, path nel checkout, dimensione, UTF-8 e chiavi duplicate. La CI sulla head della PR è il gate per il risultato effettivo; non dichiarare i test superati prima del completamento della run.

## Passi successivi

1. Integrare intake V1-C e piano policy senza appiattire gli scope.
2. Aggiungere state machine orchestrata, claim esplicito e recovery solo supervisionato.
3. Implementare workspace isolato e runner argv-only con comandi nominati e allowlist fissa; nessuna shell generica.
4. Aggiungere scanner segreti dedicato, limiti effettivi di timeout/output e report.
5. Integrare la pubblicazione draft soltanto dopo tutte le verifiche.
6. Test sintetici avversariali e, separatamente, test read-only su checkout sacrificabile Termux.

Goose resta assente e hard-disabled. Nessun polling, merge, push a main, deployment o modifica runtime.
