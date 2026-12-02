# TAB — Goose executor su Termux principale

**Decisione:** per l'early alpha TAB può invocare Goose direttamente nel profilo Termux principale. Non si introduce container, VM, PRoot, utente Android secondario o runner remoto. Il processo non è una sandbox: opera con i permessi del medesimo UID Termux e può raggiungere file, processi e rete accessibili a quell'utente. Questo rischio residuo è accettato per la fase attuale, dato che Termoose non è ancora un servizio quotidiano.

Questa decisione sostituisce il precedente requisito di isolamento OS come prerequisito assoluto. Non modifica i limiti operativi TAB né autorizza un deployment runtime implicito.

## Controlli mantenuti

- La LocalPolicy è locale, owner-controlled, esterna al checkout e caricata prima dell'intake.
- `allow_goose_execution` resta `false` per default; per abilitare un task il supervisore deve modificarla esplicitamente in `true`.
- La policy deve specificare `expected_android_user_id: 0`; il worker rifiuta l'esecuzione da profili Android diversi dal principale.
- Il task remoto è input non attendibile. Non può concedere permessi, ampliare lo scope o modificare la policy.
- Goose opera nella workspace snapshot preparata da TAB.
- Il comando è one-shot; nessun polling continuo, scheduler, servizio o retry automatico.
- Timeout, limite output, limite turni, process-group cleanup best-effort e audit receipt restano attivi.
- Il provider router locale usa il token già presente in `~/.config/kai-router/auth.env`: TAB legge esclusivamente la singola assegnazione `KAI_ROUTER_KEY` (senza eseguire il file), ne verifica owner e permessi privati e la passa a Goose nell'ambiente del processo. Il token non viene scritto nei report o nel repository.
- I controlli statici trusted e il secret scan vengono eseguiti dopo Goose. Se falliscono o hanno esito incerto, la pubblicazione è bloccata.
- La pubblicazione richiede un grant locale distinto `allow_publication: true` e il flag CLI `--publish`; produce esclusivamente branch e draft PR. Mai merge, auto-merge o push a `main`.

## Limiti dichiarati

Prompt, cwd, branch Git e policy applicativa non impediscono a Goose o alle sue estensioni di accedere ad altre risorse dello stesso UID. Il processo può leggere configurazioni e credenziali che Termux rende accessibili al suo utente e può usare la rete disponibile. Il prompt vieta queste azioni ma non è un controllo OS. Il secret scan è euristico e non sostituisce review.

Per questa fase non si tenta di eliminare questo rischio costruendo un'infrastruttura di isolamento separata. Se il modello di utilizzo cambia o emergono dati/servizi sensibili esposti allo stesso UID, la decisione andrà rivalutata.

## Uso CLI

```bash
python -m coordination.worker.orchestrator_cli \
  --repo "$HOME/termoose" \
  --policy "$HOME/.config/termoose/tab-policy.json" \
  execute TASK_ID --goose-bin "$(command -v goose)"
```

La pubblicazione non è attivata da questo comando. Per richiederla occorre aggiungere `--publish` e avere il grant separato nella policy locale.

## Stato

- Codice V1-AD disponibile nella PR draft dedicata, stacked su V1-AC.
- Nessuna modifica runtime o policy locale effettuata da questa tranche.
- Nessuna invocazione Goose reale o task remoto eseguito da questa tranche.
- Il primo test sintetico sul dispositivo richiederà un passaggio operativo separato.
