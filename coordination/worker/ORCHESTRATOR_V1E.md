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

La policy è passata come oggetto Python dal chiamante. Questa tranche non introduce un loader di policy: evitare che un file remoto o una configurazione presente nel checkout possa diventare accidentalmente autorità locale.

## Stato volutamente non operativo

Il piano dichiara sempre:

- execution=not-performed
- goose=not-invoked
- publication=not-authorized
- polling=not-started

Non esistono runner, workspace manager, polling, claim automatico, retry o provider di pubblicazione in questo modulo. La creazione di un piano non autorizza alcuna esecuzione. Il Git adapter V1-C resta una CLI separata e non viene invocato da questo planner.

## Verifiche

La suite tests/coordination/test_orchestrator.py copre allowlist dei controlli, hash task, scope AND locale/remoto, esclusioni, limite file e rifiuto di pattern non sicuri. La CI sulla head della PR è il gate per il risultato effettivo; non dichiarare i test superati prima del completamento della run.

## Passi successivi

1. Definire un loader di policy locale con percorso esterno al checkout, permessi/ownership controllati e parsing JSON rigoroso.
2. Integrare intake V1-C e piano policy senza appiattire gli scope.
3. Aggiungere state machine orchestrata, claim esplicito e recovery solo supervisionato.
4. Implementare workspace isolato e runner argv-only con comandi nominati e allowlist fissa; nessuna shell generica.
5. Aggiungere scanner segreti dedicato, limiti effettivi di timeout/output e report.
6. Integrare la pubblicazione draft soltanto dopo tutte le verifiche.
7. Test sintetici avversariali e, separatamente, test read-only su checkout sacrificabile Termux.

Goose resta assente e hard-disabled. Nessun polling, merge, push a main, deployment o modifica runtime.
