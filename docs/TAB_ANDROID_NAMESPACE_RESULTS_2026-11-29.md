# Esito test indipendenti namespace Android/Termux — 29 novembre 2026

## Scopo

Registrare l'esito delle prove read-only indipendenti di creazione dei namespace da Termux. Nessun test ha invocato Goose, eseguito task remoti o modificato configurazioni persistenti.

## Ambiente noto

- Binario: `/data/data/com.termux/files/usr/bin/unshare`.
- Versione: util-linux `2.42.4`.
- Le prove sono state lanciate dal contesto applicativo Termux non-root già descritto nel preflight.

## Risultati

| Namespace | Comando | Risultato | Exit |
|---|---|---|---:|
| User | `unshare --user` | `unshare failed: Invalid argument` | 1 |
| Mount | `unshare --mount` | `unshare failed: Operation not permitted` | 1 |
| PID | `unshare --pid --fork` | `unshare failed: Operation not permitted` | 1 |
| Network | `unshare --net` | `unshare failed: Operation not permitted` | 1 |

A differenza della prima serie di prove, questa serie non antepone la creazione di un user namespace ai test mount/PID/network: ogni risultato è quindi indipendente dal fallimento di `--user`.

## Interpretazione tecnica

- La creazione di user namespace con il comando provato fallisce con `EINVAL` (`Invalid argument`). Il risultato non identifica da solo se la causa sia una limitazione/configurazione del kernel, una restrizione Android o un'incompatibilità del contesto.
- La creazione dei namespace mount, PID e network è rifiutata con `EPERM` (`Operation not permitted`) dal contesto Termux corrente.
- Gli errori non dimostrano che il kernel Android sia privo del supporto a tali namespace; dimostrano che il processo Termux testato non è riuscito a crearli con queste invocazioni.
- I link `/proc/self/ns/mnt` e `net` precedentemente osservati identificano namespace correnti, non autorizzano né dimostrano la creazione di nuovi namespace isolati.

## Decisione per TAB

**La strategia di sandbox basata su `unshare` non è disponibile nel contesto Termux verificato e non può essere usata come prerequisito operativo su questo dispositivo.**

Il gate Goose resta bloccante:
- nessuna invocazione di Goose da task remoti;
- nessun runner di codice non attendibile;
- nessun polling/claim che possa condurre all'esecuzione;
- nessuna modifica runtime o installazione di strumenti per aggirare le restrizioni.

PRoot, directory dedicate, prompt e approval modes non sono sostituti di un confine OS. Non si deve tentare di aggirare `EPERM` tramite root, escalation, modifiche al sistema o installazioni non autorizzate.

## Alternative architetturali da valutare (non approvate)

1. Mantenere TAB Git-only e non esecutivo su Termux.
2. Valutare un executor remoto isolato, mantenendo Termux come agente operativo/orchestratore solo se la separazione delle capacità e dei dati è dimostrabile.
3. Valutare un diverso confine di sicurezza supportato e verificabile sul dispositivo, solo con threat model, test avversariali, limiti di risorse e autorizzazione esplicita.

Queste sono opzioni di progettazione, non decisioni di deployment. Nessuna alternativa è stata installata o provata.

## Evidenze e limiti

I risultati sono trascritti dall'output Termux fornito dall'utente il 29 novembre 2026. Non sono stati eseguiti test indipendenti sul dispositivo da questa sessione. Le prove verificano esclusivamente la creazione dei namespace richiesta da `unshare`; non costituiscono una valutazione generale del kernel né una certificazione di sicurezza.

Documento correlato: `docs/TAB_ANDROID_NAMESPACE_PREFLIGHT_2026-11-29.md`.
