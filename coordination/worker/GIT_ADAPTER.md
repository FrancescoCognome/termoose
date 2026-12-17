# TAB V1-C — Git adapter

**Stato:** implementazione del trasporto Git; richiede revisione e prove su Termux prima dell'uso reale. Il publisher CLI legacy è disabilitato in V1-O. Non invoca Goose.

## Componenti

- `git_adapter.py`: Git CLI senza shell, ambiente subprocess allowlist, fetch e validazione fail-closed dell'inbox, claim remoto su ref univoco non sovrascrivibile, primitive di push di basso livello per branch `agent/goose/TAB-...` (non esposte dal percorso operativo).
- `GitHubCliPullRequestProvider`: primitiva di basso livello per PR draft tramite `gh`; non è collegata a un publisher autorizzato.
- `git_cli.py`: comandi espliciti `list` e `claim`; `publish` è disabilitato e fallisce chiuso prima di aprire il checkout o contattare GitHub.

Il checkout deve essere dedicato al worker e già configurato con un remote autenticato. HTTPS URL con username/password incorporati sono rifiutati. Per il trasporto Git usare SSH agent o Git credential helper; per le PR usare `gh auth login` e `gh auth setup-git` (non eseguire il login in CI).

## Uso locale

```bash
python -m coordination.worker.git_cli --repo /percorso/checkout list
python -m coordination.worker.git_cli --repo /percorso/checkout claim TAB-YYYYMMDD-NNN
```

La CLI non crea checkout, non configura credenziali, non modifica la policy e non invoca Goose. Il comando `publish` è mantenuto soltanto per restituire un errore esplicito (exit code 2); non inizializza GitTransport, non legge file e non effettua operazioni di rete. Il precedente uso di scope passati via CLI non garantiva l'applicazione end-to-end della policy e del report V1-N. `claim` crea `refs/heads/tab/claims/<task_id>` con un commit figlio del commit che contiene il task. Il ref è creato con un empty force-with-lease, che impone atomicamente che il ref remoto non esista già; non può aggiornare un claim preesistente, neppure se il ref esistente punta a un antenato del commit tentato. Se esiste già, il worker si arresta e non effettua takeover. L'API claim accetta expected_task_sha256 e expected_task_commit: dopo la pianificazione sotto policy locale, il worker rifà il fetch e rifiuta il claim se cambia il digest JSON o il commit Git che ne attesta la provenienza. In caso di esito remoto incerto, verificare manualmente il ref prima di riprovare.

## Limiti

- V1-C non esegue polling continuo: `list` è una singola lettura esplicita.
- Nessun recupero automatico di claim orfani.
- Il provider PR corrente usa GitHub CLI; l'interfaccia resta isolata per un futuro adapter Forgejo/Gitea.
- Push e PR richiedono credenziali già predisposte localmente.
- V1-N è un preflight non mutante; nessun publisher operativo è attivo. Le primitive di push/PR di basso livello non sono un sostituto del gate.
- Nessun merge, auto-merge, push a `main`, deploy o modifica runtime.
- Goose non viene avviato.
- Test di integrazione usano un remote Git bare locale sintetico, senza rete o credenziali.


## Integrità del remote — V1-P

Il trasporto rifiuta configurazioni con più URL di fetch, più URL di push o URL di push diverso dall'unico URL di fetch. Il confronto usa gli URL effettivi restituiti da Git (incluse le regole `insteadOf` risolte), così un `pushurl` separato non può deviare la pubblicazione verso un host differente.

La configurazione Git locale del checkout resta comunque una radice di fiducia: checkout e remote devono essere predisposti dall'operatore e non importati da repository/task non attendibili. Questo controllo non sostituisce un'allowlist dell'host né un isolamento OS.
