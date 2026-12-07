# TAB V1-C — Git adapter

**Stato:** trasporto Git in PR draft #45; publisher CLI legacy disabilitato e branch multi-commit rifiutati nella PR draft successiva; non installato né eseguito su Termux.

## Funzioni

- Fetch del branch task configurato e lettura dei file JSON in `coordination/inbox/`.
- Validazione UTF-8 strict, limite 64 KiB, chiavi duplicate, schema v1, path, nome file e stato `pending`.
- Claim remoto con ref `refs/heads/tab/claims/<task_id>`, creato con empty force-with-lease: il server deve confermare atomicamente che il ref non esiste già; verificato rileggendo il remote.
- Le primitive push/PR restano nel codice storico, ma il comando CLI `publish` è disabilitato prima di aprire il checkout o contattare GitHub.
- Il trasporto rifiuta branch di pubblicazione che non siano un singolo commit snapshot direttamente figlio della base approvata.
- Test con repository bare locale sintetico, senza rete o credenziali.

## Prerequisiti locali (non ancora da eseguire)

- Checkout Git dedicato al worker, con remote `origin` configurato senza credenziali incorporate nell'URL.
- Autenticazione Git tramite SSH agent o Git credential helper.
- GitHub CLI `gh` autenticata localmente per l'apertura delle PR.
- Python 3.10+ e Git disponibili.

TAB non configura né legge credenziali, non installa strumenti e non modifica il checkout dell'utente durante questa tranche.

## Comandi

```bash
python -m coordination.worker.git_cli --repo /percorso/checkout list
python -m coordination.worker.git_cli --repo /percorso/checkout claim TAB-YYYYMMDD-NNN
```

`list` e `claim` sono operazioni esplicite, non un demone di polling. Il comando `publish` è mantenuto solo per compatibilità e fallisce chiuso con exit code 2 prima di ogni accesso al checkout o alla rete. Non esiste ancora un publisher operativo integrato con LocalPolicy e report.

## Sicurezza e limiti

- I comandi Git sono invocati con argv, mai tramite shell.
- Prompt interattivi Git disabilitati; timeout e output diagnostico minimizzati.
- URL HTTPS con username/password incorporati rifiutati.
- Task remoti non sono autorizzazioni; ogni task invalido blocca l'intero intake.
- Claim esistenti o ambigui bloccano il task; nessun takeover automatico.
- Il claim è un ref immutabile, non una lease: claim orfani richiedono recovery supervisionato.
- Nessun polling continuo, invocazione Goose, merge, auto-merge, push a `main`, deploy o modifica runtime.
- GitHub CLI è il provider PR iniziale; un adapter futuro può supportare Gitea/Forgejo senza cambiare il protocollo Git.

## Test

```bash
python -m unittest discover -s tests/coordination -p 'test_*.py' -v
```

I test del trasporto usano remote bare locali temporanei e non necessitano di credenziali reali.
