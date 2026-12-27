# TAB — login locale settimanale dell'operatore

**Stato:** proposta sul branch `feat/tab-weekly-local-auth-20261227`; non ancora merged, installata o attivata su Termux.

## Scopo

Il login settimanale è un controllo locale di presenza dell'operatore prima di avviare un entrypoint operativo sensibile del bridge. Non è un grant e non autorizza una specifica operazione.

Il controllo si aggiunge ai meccanismi TAB già esistenti, senza sostituirli:

1. login locale valido;
2. preflight bounded e verifica dei riferimenti fissati;
3. preview completa del grant;
4. conferma TTY esplicita `CONFERMA`;
5. claim durevole monouso nel ledger;
6. esecuzione dei soli stage già autorizzati e registrazione degli outcome.

La password settimanale non apre dispatcher, polling, publisher, mutazioni GitHub o Goose.

## Contratto

- La password è scelta e digitata esclusivamente sul dispositivo, tramite prompt nascosto `getpass`; se `getpass` non riesce a disabilitare l'echo e genera `GetPassWarning`, setup/login abortiscono prima di leggere la password (fail-closed).
- Non va inserita in chat, allegati, system prompt, argomenti CLI, variabili d'ambiente, repository, commenti, receipt o log.
- Lunghezza minima: 12 caratteri; massimo 1.024 byte UTF-8.
- Il dispositivo conserva un salt casuale da 16 byte e un verificatore derivato con scrypt (`N=32768, r=8, p=1, dkLen=32`). La password in chiaro non viene persistita.
- Il file delle credenziali è locale, con permessi `0600`; le directory sono verificate private (`0700`). File non regolari, symlink, hard link, owner o permessi non conformi sono rifiutati.
- Un login corretto crea una sessione locale con durata massima di sette giorni.
- La scadenza usa `CLOCK_BOOTTIME` e l'identità di boot del kernel; rollback, clock/boot ID non disponibili o dati incoerenti causano il rifiuto.
- Un riavvio del dispositivo invalida la sessione anche se non sono trascorsi sette giorni: è una scelta fail-closed, quindi la durata effettiva può essere inferiore a una settimana.
- Il controllo non accetta password da input non interattivo. Una verifica errata non crea né rinnova la sessione.
- Il setup iniziale non sovrascrive una credenziale già presente. In questa tranche non è previsto un comando di reset/cambio password.

## Comandi locali

Dalla root del repository:

```bash
python -m coordination.worker.pr_cluster_operator_auth_cli setup
python -m coordination.worker.pr_cluster_operator_auth_cli login
python -m coordination.worker.pr_cluster_operator_auth_cli status
```

- `setup`: configura una sola volta la password e apre la prima sessione; richiede due inserimenti nascosti.
- `login`: verifica la password e rinnova la finestra settimanale.
- `status`: mostra soltanto stato e secondi residui; non mostra dati del verificatore.
- Gli entrypoint operativi V1-A, verifier PR legacy e approved fixed-byte smoke richiedono automaticamente un login valido prima di creare il client GitHub o leggere credenziali. Anche l'orchestrator legacy applica il gate a `prepare`, `run`, `publish` e `poll-once --prepare-task-id`. Se la sessione è scaduta, chiedono la password una volta; se il login non è configurato, indicano il comando di setup.

## Confini e limiti

Questo controllo riduce gli avvii accidentali e aggiunge una richiesta di presenza dell'operatore. Usa una passphrase lunga e non riutilizzata: il verificatore scrypt rallenta i tentativi offline, ma questa tranche non implementa lockout o rate limiting persistente. **Non è una barriera contro codice malevolo eseguito con lo stesso UID Android/Termux**: un processo con lo stesso UID può leggere o modificare i file locali, automatizzare tentativi e aggirare un controllo basato su file. Non equivale a Android Keystore, isolamento OS, autenticazione hardware o protezione contro root. La sicurezza del bridge continua a dipendere da allowlist, pinning, lease, grant, conferma, claim monouso, audit e gate separati.

La sessione settimanale non viene convertita in un grant di sette giorni. I grant TAB mantengono il TTL approvato (default 20 minuti), il legame alla singola sessione HOME e il consumo monouso. Ogni nuova sessione HOME continua a invalidare i grant AVAILABLE precedenti e a classificare i claim incompleti come `IN_DOUBT`.

In questa tranche il gate è collegato ai tre entrypoint manuali del bridge (CLI V1-A, verifier PR legacy e approved fixed-byte smoke) e, in modo selettivo, all'orchestrator legacy. Nell'orchestrator richiedono login `prepare`, `run`, `publish` e `poll-once --prepare-task-id`; restano senza login `plan`, `check`, `publish-plan`, `poll-once` senza preparazione, `poll-bounded` e `inspect-recovery`. `claim` resta disabilitato; `execute` resta hard-disabled e non usa il login per aprire il gate Goose. Diagnostica e intake read-only restano utilizzabili senza login. Qualsiasi altro entrypoint operativo sensibile (incluso un eventuale publisher receipt-only) dovrà integrare lo stesso controllo prima di essere reso invocabile. Non viene introdotto un secondo ledger o un secondo sistema di grant.

## Verifiche richieste

La CI deve coprire setup, mancata sovrascrittura, password errata, file/dir non privati, symlink, scadenza, rollback del clock, cambio boot, sessione valida tra processi, rifiuto del fallback `getpass` con echo non disattivabile e blocco degli entrypoint protetti prima di qualsiasi accesso remoto o lettura delle credenziali. I test dell'orchestrator devono verificare anche che tutti i comandi esclusi dal gate continuino a funzionare senza login. I test restano mock/offline e non certificano Termux/Android.

L'installazione e l'attivazione sul dispositivo richiedono una fase separata, dopo review della PR e CI exact-head PASSED.
