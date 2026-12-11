# TAB Read-Only Auditor R3.5.2 — Termux hard-link capability — 11 dicembre 2026

## Esito device R3.5.1

Il bundle `2026.12.11-r3.5.1` è stato installato senza attivazione nella directory versionata:

`~/.local/opt/termoose-auditor/2026.12.11-r3.5.1`

Installazione confermata: 28 moduli, 392.110 byte, directory `0700`, file `0600`; source commit `21624cc8e4eb9c5b5f360943da97e8d394fc1c14`, worker tree `7c790bfa4c97ca9656bfc8a73a9b85d3ed9d9388`. Nessuna attivazione, rete, modifica al checkout o esecuzione.

La prima invocazione diretta del file Python ha fallito per import relativo; l'avvio corretto come modulo (`python -m coordination.worker.readonly_auditor --doctor`) ha poi rilevato un problema di compatibilità: su quel runtime Termux l'attributo `os.link` non è disponibile. Il doctor R3.5.1 accedeva direttamente a `os.link` e terminava con `AttributeError`, senza produrre un report. Di conseguenza doctor e self-test R3.5.1 non sono considerati superati. Il bundle rimane inattivo e non viene sovrascritto.

## Correzioni R3.5.2

- Il doctor controlla la disponibilità di `os.link` in modo difensivo e, se assente, restituisce `status=blocked` con il check `fs-dir_fd_link` bloccato; non deve più generare un traceback.
- Il report store verifica la disponibilità di hard-link prima di creare directory o file. Se la primitiva manca, rifiuta la persistenza con `ReportStoreError`.
- Non viene introdotto un fallback a `rename` o altra pubblicazione che potrebbe sovrascrivere un report esistente: la garanzia atomica no-overwrite resta obbligatoria.
- Aggiunti test per doctor e report store in assenza di `os.link`.

## Bundle

Manifest distinto: [TAB Read-Only Auditor R3.5.2](../deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-11-r3.5.2.json)

- Versione: `2026.12.11-r3.5.2`
- Source commit: `5951ba86c1b9d3383e579b5f522842069e187165`
- Worker tree Git SHA-1: `824a35b90a5c9541ea0556d184b048bb8eddf8b3`
- 28 moduli, 392.511 byte.
- R3.5.1 resta intatto; R3.5.2 usa una destinazione versionata separata.

## CI

- Prima esecuzione sulla modifica iniziale: fallita per un import `patch` mancante nel nuovo test, non per un difetto runtime; corretta.
- Push run `48873490708`: SUCCESS.
- Pull request run `48873497496`: SUCCESS.
- Entrambi i job di validazione hanno completato correttamente; 341 test eseguiti (suite TAB inclusa).

## Stato e limiti

Il runtime Termux ha dimostrato che la primitiva `os.link` richiesta dalla pubblicazione atomica dei report non è disponibile. R3.5.2 renderà il limite esplicito e fail-closed, ma non abiliterà la persistenza privata R5 su questo runtime. Doctor deve segnalare il blocco; il self-test completo R5 deve rifiutare di dichiarare superata la verifica se il report store non può completare il round-trip.

R3.5.2 non è ancora installato sul dispositivo. Nessuna attivazione, audit reale, persistenza su HOME reale, Goose, task, bridge o router. R6 e i gate Goose restano chiusi.


## Verifica R3.5.2 su Termux — 11 dicembre 2026

L'utente ha autorizzato dry-run, installazione versionata e verifiche locali R3.5.2, senza attivazione o audit del checkout.

- Dry-run: `passed`; destinazione distinta `~/.local/opt/termoose-auditor/2026.12.11-r3.5.2`.
- Installazione: `status=installed`; 28 moduli / 392.511 byte; directory `0700`, file `0600`; source commit `5951ba86c1b9d3383e579b5f522842069e187165`; worker tree `824a35b90a5c9541ea0556d184b048bb8eddf8b3`. Attivazione non effettuata.
- Doctor: `status=blocked`; Python 3.14 e Git 2.56.1 disponibili; primitive filesystem no-follow, dir_fd, fsync e process groups disponibili, ma `fs-dir_fd_link=blocked` (`os.link` con `dir_fd` non disponibile).
- Self-test: `status=blocked`, schema `TAB-repository-audit-v1`, errore `atomic hard-link publication is unavailable on this platform`. Il self-test non ha dichiarato superato il round-trip del report store. La prova sintetica si interrompe al salvataggio del report; il contesto temporaneo viene gestito dal blocco `TemporaryDirectory` del test. Non è stato richiesto né usato lo storage reale della HOME.
- Entrambi gli output riportano `execution=not-performed`, `goose=not-invoked`, `network=not-used`, `repository_mutations=none`.

### Conclusione

R3.5.2 è installata ma inattiva e ha verificato correttamente il comportamento fail-closed. **R5 non è operativa su questo runtime Termux**: il requisito di pubblicazione atomica no-overwrite non è soddisfatto. Non si introduce un fallback a rename/replace. R3.5.1 e R3.5.2 restano installate e inattive; nessuna delle due directory è stata rimossa o sovrascritta.

Non sono stati eseguiti audit reali, persistenza su HOME reale, attivazione, modifiche a configurazioni/checkout, Goose, task, bridge o router. I gate Goose invocation/execution restano chiusi.
