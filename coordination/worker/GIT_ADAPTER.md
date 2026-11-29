# TAB V1-C — Git adapter

**Stato:** implementazione del trasporto Git e dell'apertura di draft PR; richiede revisione e prove su Termux prima dell'uso reale. Non invoca Goose.

## Componenti

- `git_adapter.py`: Git CLI senza shell, ambiente subprocess allowlist, fetch e validazione fail-closed dell'inbox, claim remoto su ref univoco non sovrascrivibile, push controllato di branch `agent/goose/TAB-...`.
- `GitHubCliPullRequestProvider`: apre PR draft tramite `gh`; l'autenticazione è gestita da GitHub CLI e non viene passata come argomento.
- `git_cli.py`: comandi espliciti `list`, `claim`, `publish`.

Il checkout deve essere dedicato al worker e già configurato con un remote autenticato. HTTPS URL con username/password incorporati sono rifiutati. Per il trasporto Git usare SSH agent o Git credential helper; per le PR usare `gh auth login` e `gh auth setup-git` (non eseguire il login in CI).

## Uso locale

```bash
python -m coordination.worker.git_cli --repo /percorso/checkout list
python -m coordination.worker.git_cli --repo /percorso/checkout claim TAB-YYYYMMDD-NNN
python -m coordination.worker.git_cli --repo /percorso/checkout publish agent/goose/TAB-YYYYMMDD-NNN --expected-base SHA_COMPLETO --include "docs/**" --exclude "docs/private/**" --title "..." --body-file /percorso/report.md
```

La CLI non crea checkout, non configura credenziali, non modifica la policy e non invoca Goose. Il comando `publish` richiede la base SHA completa e almeno un pattern `--include`; `--exclude` prevale sempre. Questi pattern devono provenire da una decisione locale approvata, non essere copiati ciecamente dal task remoto. `claim` crea `refs/heads/tab/claims/<task_id>` con un commit figlio del commit che contiene il task. Il ref è creato con un empty force-with-lease, che impone atomicamente che il ref remoto non esista già; non può aggiornare un claim preesistente, neppure se il ref esistente punta a un antenato del commit tentato. Se esiste già, il worker si arresta e non effettua takeover. L'API claim accetta anche expected_task_sha256: dopo la pianificazione sotto policy locale, il worker rifà il fetch e rifiuta il claim se il digest del task è cambiato. In caso di esito remoto incerto, verificare manualmente il ref prima di riprovare.

## Limiti

- V1-C non esegue polling continuo: `list` è una singola lettura esplicita.
- Nessun recupero automatico di claim orfani.
- Il provider PR corrente usa GitHub CLI; l'interfaccia resta isolata per un futuro adapter Forgejo/Gitea.
- Push e PR richiedono credenziali già predisposte localmente.
- Il report deve essere già incluso nel branch prima del comando `publish`.
- Nessun merge, auto-merge, push a `main`, deploy o modifica runtime.
- Goose non viene avviato.
- Test di integrazione usano un remote Git bare locale sintetico, senza rete o credenziali.
