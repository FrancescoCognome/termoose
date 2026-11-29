# TAB V1-K — preparazione supervisionata one-shot

**Stato:** la CLI espone `prepare TASK_ID`, che unisce validazione policy, claim remoto esplicito, fetch della base locale approvata, creazione workspace e report claimed. Non avvia Goose né controlli statici.

## Flusso

1. Fetch singolo dell'inbox e verifica task/policy.
2. Il campo opzionale task `base_ref` (default `main`) deve appartenere a `LocalPolicy.allowed_base_refs`, definito nel file locale esterno al checkout.
3. Fetch della base approvata e risoluzione a commit SHA completo, prima di creare il claim.
4. Claim remoto esclusivo legato allo SHA-256 esatto del task e del piano; nessun takeover o retry.
5. Re-fetch inbox e verifica task digest e plan digest.
6. Creazione snapshot privata V1-H da quel commit, con manifest V1-I.
7. Aggiornamento dello stato locale sotto `.git/tab-state` con base commit e receipt workspace.
8. Report locale `phase=claimed`, con base ref e commit SHA esatto, check tutti `not-run`, execution non avvenuta e Goose non invocato.

Se il fetch base fallisce, il claim non viene creato. Se il claim riesce ma la workspace o la persistenza falliscono, il task resta claimed e richiede recovery manuale. Non vengono creati nuovi claim né tentati retry automatici.

## Policy locale

Il loader accetta il nuovo campo opzionale `allowed_base_refs`, default `["main"]`. Esempio:
```json
{
  "policy_id": "termux-local-v1",
  "allowed_checks": ["workspace-integrity", "path-scope", "secret-scan", "python-syntax", "json-syntax"],
  "required_checks": ["workspace-integrity", "path-scope", "secret-scan"],
  "allowed_include": ["docs/**", "coordination/**"],
  "denied_paths": ["docs/private/**"],
  "allowed_base_refs": ["main"]
}
```

I task non possono selezionare branch fuori allowlist. I base ref vengono validati contro path traversal e ref malformati prima del fetch.

## CLI

`python -m coordination.worker.orchestrator_cli --repo /path/to/checkout --policy /absolute/local/policy.json prepare TAB-YYYYMMDD-NNN`

`prepare` è un'azione esplicita che scrive un claim remoto e stato/report/workspace locali. Non è polling e non è una dry-run.

## Limiti

La workspace è una snapshot privata senza metadata Git. Non è un ambiente modificabile/committabile completo né una sandbox OS. Nessun runner, check automatico, modifica file, commit, push, PR, polling o Goose. L'esecuzione Goose resta bloccata dal gate OS. Le PR rimangono draft e non vengono integrate automaticamente.
