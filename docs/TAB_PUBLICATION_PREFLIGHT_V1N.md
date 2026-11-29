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
