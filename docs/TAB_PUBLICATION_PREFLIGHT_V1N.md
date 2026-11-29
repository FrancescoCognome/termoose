# TAB V1-N — publication preflight (non-mutating)

**Stato:** implementazione candidata in PR #57; non è un publisher e non autorizza la pubblicazione.

## Scopo

V1-N aggiunge un gate deterministico che verifica che l'evidenza prodotta da `check` sia coerente prima di preparare una futura pubblicazione. Il gate richiede:

- identità task, piano e policy locale coerenti;
- report della fase `checks` con stato `passed`;
- commit base identico a quello verificato;
- tutti i `required_checks` locali in stato `passed`;
- `secret-scan` obbligatorio passato e nessun finding;
- diff non vuoto entro il limite locale;
- scope locale/task nuovamente verificato.

L'output lega task, policy, plan digest, base commit, elenco path, hash del diff e hash del report.

## Comando

```text
python -m coordination.worker.orchestrator_cli --repo CHECKOUT --policy POLICY publish-plan TASK_ID
```

Il comando ripete i controlli statici trusted e produce un candidato branch `agent/goose/TAB-...`. Non crea commit, non modifica refs, non esegue push, non apre PR e non invoca Goose.

## Limiti

- La workspace deve essere stata modificata da un passaggio autorizzato; oggi TAB non integra ancora un runner né Goose.
- Il secret scanner resta euristico e non esaustivo.
- Il report e lo stato locale non sono una barriera contro processi ostili con lo stesso UID.
- Il gate non certifica la sicurezza del codice, non sostituisce review umana e non autorizza merge.
- Nessun polling, takeover, retry automatico o recovery automatico.

## Prossimo gate

Prima del publisher effettivo servono: runner confinato a livello OS, limiti CPU/memoria/tempo/output applicati fuori dal processo task, scanner segreti dedicato o integrazione verificata, commit-tree costruito dalla sola workspace verificata, controllo remoto della base e pubblicazione esclusivamente draft. Goose resta bloccato finché non è dimostrato l'isolamento OS.


## Gate aggiuntivo — publisher legacy disabilitato

La review cumulativa ha individuato che il comando V1-C `git_cli publish` poteva effettuare push e creare una PR usando scope passato via CLI, senza consumare l'evidenza del report V1-N. Questo percorso è disabilitato in V1-O e fallisce prima di qualsiasi accesso al repository o alla rete.

`publish-plan` resta l'unico percorso di preparazione pubblicazione documentato, ma non muta GitHub. Non esiste ancora un publisher operativo. Le primitive Git di basso livello non devono essere invocate come sostituto del gate: una futura integrazione dovrà verificare nuovamente report, task, plan, policy, base SHA, scope e secret scan prima di qualsiasi push, creando esclusivamente PR draft.


## Provenienza del task inbox — V1-U

Il comando `publish-plan` esegue i controlli statici e poi rifetch dell'inbox per ricostruire il piano. La seconda lettura deve riferirsi allo stesso commit inbox e allo stesso digest del task registrati nel report dei controlli; un re-commit dello stesso contenuto non deve produrre un piano con provenienza diversa da quella verificata.

V1-U confronta entrambi i valori prima di costruire il piano di pubblicazione e blocca il flusso chiedendo di ripetere i controlli se uno dei due cambia. Il preflight resta non mutante e non sostituisce le verifiche immediatamente precedenti a un eventuale publisher futuro.
