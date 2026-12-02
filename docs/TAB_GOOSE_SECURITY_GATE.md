# TAB — Goose execution controls for early alpha

**Decisione aggiornata:** Goose può essere invocato direttamente nel profilo Termux principale per l'early alpha. Non è richiesto un container, VM, PRoot, profilo Android secondario o runner remoto. Il requisito di isolamento OS come prerequisito assoluto è ritirato.

## Rischio residuo accettato

Goose e le sue estensioni operano con i permessi del processo Termux che li avvia. Non esiste un confine OS che li limiti alla workspace TAB: possono accedere a file, processi, configurazioni, credenziali e rete raggiungibili dallo stesso UID. CWD, branch Git, prompt, approval modes e LocalPolicy non costituiscono una sandbox.

Questo rischio è accettato nella fase early alpha perché Termoose non è ancora usato come sistema quotidiano. La decisione va rivalutata se aumentano i dati o i servizi sensibili disponibili allo stesso UID. Non si deve mai descrivere questa modalità come isolata o sandboxed.

## Controlli applicativi obbligatori

1. **Policy indipendente:** LocalPolicy owner-controlled, file regolare e privato, esterno al checkout. Il task remoto non può modificarla né fornire grant.
2. **Opt-in esplicito:** `allow_goose_execution` è `false` per default. Per abilitare l'esecuzione deve essere impostato localmente a `true`, con `expected_android_user_id: 0`.
3. **Profilo:** l'executor verifica Android user ID 0 e rifiuta il profilo secondario.
4. **Task non attendibile:** il contenuto remoto è serializzato come dati; non può ampliare scope, cambiare policy, scegliere binario, pubblicare o autorizzare azioni.
5. **Workspace:** Goose parte dalla workspace snapshot preparata da TAB. È una misura organizzativa, non un confine filesystem.
6. **Esecuzione one-shot:** un task selezionato esplicitamente; niente loop, scheduler, servizio persistente o retry automatico.
7. **Limiti:** percorso binario esplicito, preflight CLI, timeout, limite output, limite turni, ambiente subprocess ridotto, process-group cleanup best-effort e receipt di audit.
8. **Post-check:** dopo Goose TAB ricontrolla integrità, scope, sintassi e segreti. Se i controlli falliscono o sono incerti, non pubblica.
9. **Pubblicazione separata:** `allow_publication: true` e flag CLI `--publish` sono entrambi necessari. La pubblicazione crea branch e draft PR soltanto. Nessun merge, auto-merge o push a `main`.
10. **Supervisione:** task remoti non sono autorizzazioni. Operazioni distruttive, accesso a dati personali, modifiche runtime, credenziali e deployment restano fuori scope e richiedono approvazione esplicita.

## Limiti tecnici

- Il secret scan attuale è euristico, non uno scanner completo.
- Il timeout e la terminazione del process group sono best-effort, non un limite kernel.
- L'ambiente ridotto non impedisce a Goose di leggere file accessibili al suo UID.
- Le estensioni Goose abilitate nella configurazione locale possono ampliare le capacità; prima dell'uso operativo vanno inventariate e mantenute al minimo ragionevole. Non copiare segreti in nuovi profili e non stampare configurazioni o token nei log.
- L'executor non configura né modifica la policy locale, le estensioni Goose o i servizi Termux.

## CLI

```bash
python -m coordination.worker.orchestrator_cli \
  --repo "$HOME/termoose" \
  --policy "$HOME/.config/termoose/tab-policy.json" \
  execute TASK_ID --goose-bin "$(command -v goose)"
```

La pubblicazione non è richiesta dal comando. Per richiederla esplicitamente aggiungere `--publish`, con il grant separato nella policy locale.

## Stato

- Il supporto V1-AD è implementato nella PR draft dedicata, stacked su V1-AC.
- `allow_goose_execution` resta false per default.
- Nessuna policy locale, configurazione Goose o runtime Termux è stata modificata da questa PR.
- Nessun task remoto o invocazione Goose reale è stata eseguita da questa PR.
- Il primo test sintetico sul dispositivo richiede un passaggio operativo separato.
