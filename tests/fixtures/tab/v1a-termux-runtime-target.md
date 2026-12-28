# V1-A / V1-B Termux runtime test target

**Stato:** fixture documentale temporanea per una singola verifica manuale del bridge TAB; non destinata al merge.

## Pin della fixture

- Repository: `FrancescoCognome/termoose` (ID `1473002773`).
- Base: `main` al commit `234876d52b7fbe07e646afa2970bca07af6efbc8`.
- Branch head: `chore/v1a-termux-runtime-fixture-20261228-r4`.
- Il commit head effettivo deve essere letto dalla PR #311 appena aggiornata e verificato tramite GitHub prima di qualsiasi esecuzione. Non dedurlo dal contenuto di questo file.

## Scopo e contenuto

Questo file fornisce un diff innocuo e documentale per una singola verifica runtime manuale del percorso V1-A (prepare pinned + audit trusted read-only) seguito, solo se V1-A completa, dal publisher receipt-only V1-B come capability separata e opt-in.

La fixture non contiene codice eseguibile, script, workflow, credenziali, configurazioni runtime, percorsi locali, dati del dispositivo o dati personali. È un input temporaneo di test, non documentazione canonica del prodotto e non deve essere aggiunto al catalogo documentale.

## Confini del test

- Esecuzione esclusivamente manuale, foreground, one-shot, con repository, PR, base SHA, head ref e head SHA esplicitamente fissati ai valori letti da GitHub.
- Fetch anonimo HTTPS del repository pubblico allowlisted; nessun fallback autenticato e nessuna lettura di token nella fase V1-A.
- Modalità `--no-report-persistence` esplicita: il report completo resta in memoria per la validazione e non viene salvato nel report-store R5.
- V1-A richiede una nuova preview e un grant locale HOME legato alla sessione, con conferma TTY esplicita.
- V1-B è separata e può essere invocata soltanto dopo una receipt V1-A completata; richiede una seconda preview, un grant locale distinto e una seconda conferma TTY esplicita.
- L'unico effetto GitHub ammesso per V1-B è al massimo un POST di commento contenente la receipt canonica sulla PR selezionata, seguito da read-back GET-only. Il PAT publisher conserva permesso repository-wide `Issues: write`; il codice limita la destinazione del commento, ma non restringe lo scope del PAT. La receipt resta self-reported.
- Nessuna label viene modificata. Nessun dequeue/requeue, polling, dispatch automatico/remoto, esecuzione di codice PR, Goose/Mercury/Kai o altra capability.
- Nessun codice della PR viene eseguito: niente hook, test, build o script controllati dalla PR.
- Se V1-A o il preflight bloccano, V1-B non deve essere invocata e non deve esserci POST. Se la receipt risulta già presente, il publisher deve restare read-only e restituire `already_published`. In caso di esito ambiguo, mismatch o IN_DOUBT, fermarsi e riconciliare con sole GET senza retry automatico.

Questa fixture non amplia autorizzazioni, non abilita funzionalità automatiche e non costituisce una richiesta di merge. L'autorizzazione owner copre una sola prova manuale V1-A + V1-B su questa PR fixture; non autorizza usi futuri del token o delle capability.
