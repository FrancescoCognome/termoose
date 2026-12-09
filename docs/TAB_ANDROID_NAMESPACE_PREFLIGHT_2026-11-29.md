# Preflight namespace Android/Termux — 29 novembre 2026

## Scopo

Registrare l'esito dei primi tentativi non invasivi di verifica dei namespace Linux da Termux. Queste prove non invocano Goose, non eseguono task remoti e non modificano configurazioni o runtime.

## Evidenze fornite dal dispositivo

- `unshare` risolve a `/data/data/com.termux/files/usr/bin/unshare`.
- Versione: util-linux `2.42.4`.
- La prova combinata `unshare --user --map-root-user` è fallita con `unshare failed: Invalid argument`, exit code 1.
- La stessa prova combinata era stata usata anche prima dei tentativi `--mount`, `--pid --fork` e `--net`: il fallimento iniziale del namespace utente impedisce di considerare quei tre test come prove indipendenti.
- Nel processo corrente, `/proc/self/ns/mnt` e `/proc/self/ns/net` hanno restituito rispettivamente `mnt:[4026535629]` e `net:[4026531840]`.
- `/proc/self/ns/user` e `/proc/self/ns/pid` non hanno prodotto un link leggibile tramite `readlink` nel test riportato.
- `/proc/sys/user/max_user_namespaces` e `/proc/sys/kernel/unprivileged_userns_clone` non risultano leggibili/disponibili da Termux.

## Interpretazione

L'evidenza dimostra soltanto che il tentativo di creare un user namespace con le opzioni usate è fallito con `EINVAL`. Non identifica da sola la causa (configurazione/limitazione del kernel Android, restrizione del contesto applicativo o altra incompatibilità).

La presenza dei riferimenti `mnt` e `net` descrive i namespace del processo corrente; non dimostra che Termux possa crearne di nuovi o isolare un processo figlio. I namespace `pid` e `user` non sono stati confermati dal controllo `readlink`.

## Prossimo test read-only

Eseguire prove indipendenti, senza anteporre `--user`, per distinguere il comportamento dei singoli namespace. Ogni comando avvia soltanto una shell effimera nel namespace richiesto e stampa il risultato; non monta filesystem, non cambia configurazioni persistenti e non avvia Goose.

```bash
probe() {
  label="$1"
  shift
  echo
  echo "===== $label ====="
  unshare "$@" sh -c '
    echo "namespace creato"
    id
    for ns in user mnt pid net; do
      printf "%s: " "$ns"
      readlink "/proc/self/ns/$ns" 2>&1 || true
    done
  ' 2>&1
  echo "Exit code: $?"
}

probe USER --user
probe MOUNT --mount
probe PID --pid --fork
probe NETWORK --net
```

Queste prove possono fallire per mancanza di capability o restrizioni Android; un errore non va aggirato elevando privilegi o modificando il dispositivo.

## Decisione di sicurezza

**Gate Goose invariato e bloccante.** Non è stato dimostrato alcun confine OS utilizzabile dal worker. TAB resta limitato alle operazioni Git/documentali e ai controlli statici non esecutivi già descritti nella readiness. Non invocare Goose da task remoti.

PRoot, directory di lavoro dedicata, prompt e approval modes di Goose non sono sostituti di un confine OS. Anche un esito positivo di uno o più test `unshare` non sarebbe sufficiente da solo: servirebbero verifiche separate di isolamento filesystem, processi, rete, syscall e limiti di risorse, oltre a test avversariali.

## Provenienza e limiti

I risultati sono trascritti dall'output Termux fornito dall'utente il 29 novembre 2026. Non sono stati eseguiti test indipendenti sul dispositivo da questa sessione. Nessuna installazione, modifica runtime, lettura di credenziali o invocazione Goose è stata effettuata.
