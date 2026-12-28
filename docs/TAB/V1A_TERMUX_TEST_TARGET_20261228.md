# V1-A Termux runtime test target — 2026-12-28 (refresh r3)

**Stato:** fixture documentale temporanea per una singola verifica manuale del bridge TAB; non destinata al merge.

## Pin della fixture

- Repository: `FrancescoCognome/termoose` (ID `1473002773`).
- Base: `main` al commit `234876d52b7fbe07e646afa2970bca07af6efbc8`.
- Branch head: `docs/v1a-termux-test-target-refresh-20261228-r3`.
- Il commit head effettivo deve essere letto dalla PR appena creata e verificato tramite GitHub prima di qualsiasi esecuzione. Non dedurlo dal contenuto di questo file.

## Scopo e contenuto

Questo file fornisce un diff innocuo e documentale per una singola verifica runtime V1-A dopo le correzioni di compatibilità del profilo `--no-report-persistence`.

Questa fixture non contiene codice eseguibile, script, workflow, credenziali, configurazioni runtime, percorsi locali, dati del dispositivo o dati personali. Non modifica il catalogo documentale o il manifest: è un input temporaneo di test, non documentazione canonica del prodotto.

## Confini del test

- Esecuzione esclusivamente manuale, foreground, one-shot, con repository, PR, base SHA, head ref e head SHA esplicitamente fissati ai valori letti da GitHub.
- Fetch anonimo HTTPS del repository pubblico allowlisted; nessun fallback autenticato e nessuna lettura di token.
- Modalità `--no-report-persistence` esplicita; il report completo resta in memoria per la validazione e non viene salvato.
- Nuova preview e nuovo grant locale legato alla sessione HOME, con conferma TTY esplicita.
- Nessun codice della PR viene eseguito: niente hook, test, build o script controllati dalla PR.
- Nessuna pubblicazione di receipt/report, mutazione GitHub, operazione su label, polling, dispatch, publisher o invocazione Goose.
- Il risultato atteso è soltanto un esito locale sanitizzato e, se tutti i controlli passano, una workspace privata detached sul commit head esatto.

Questa fixture non amplia autorizzazioni, non abilita funzionalità automatiche e non costituisce una richiesta di merge. In caso di mismatch tra pin, snapshot remoto o stato locale, il test deve fermarsi senza retry automatico.
