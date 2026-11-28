# TAB — Goose execution security gate

**Stato:** gate bloccante per V1-D e per qualunque collegamento reale a Goose. Nessuna verifica o modifica del Goose installato è stata eseguita.

## Evidenza upstream

La documentazione Goose descrive `goose run` come comando headless che esegue un task e termina; supporta input da file/stdin e output JSON:
- [Running Tasks](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/running-tasks.md)
- [CLI Commands](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/goose-cli-commands.md)

La documentazione sulle estensioni segnala che il Developer Extension è abilitato per default e consente file tools e shell:
- [Using Extensions](https://github.com/aaif-goose/goose/blob/main/documentation/docs/getting-started/using-extensions.md)

È inoltre aperto upstream il finding [#12566 — developer shell tool executes LLM-supplied commands without sandbox](https://github.com/aaif-goose/goose/issues/12566). Il report descrive l'esecuzione di comandi shell forniti dal modello senza confine OS; indica riproducibilità su Linux/macOS e cita v1.52.0. Questo documento non assume che la versione installata su Termux sia quella interessata: la versione locale non è stata verificata.

Le modalità di approvazione Goose sono controlli di permesso, non una sandbox del filesystem/processo. Non vanno considerate prova che un task remoto sia confinato al checkout.

## Conseguenza per TAB

Un prompt che ordina a Goose di restare in una directory non costituisce un controllo di sicurezza. Nemmeno `cwd`, un branch Git o la revisione PR impediscono a una shell non confinata di leggere/scrivere altri file accessibili al processo o di avviare processi e connessioni di rete.

Perciò V1-D non può invocare automaticamente la configurazione Goose personale e poi dichiarare rispettato lo scope solo perché il prompt lo richiede.

## Gate obbligatorio prima dell'esecuzione

Prima di collegare Goose devono essere soddisfatte e verificate tutte le condizioni seguenti:

1. Identificare versione e percorso esatti della CLI installata.
2. Identificare le estensioni effettivamente abilitate, inclusi Developer e Extension Manager.
3. Definire un profilo TAB separato dalla configurazione Goose personale; nessuna credenziale o cronologia personale deve essere copiata automaticamente.
4. Dimostrare un confine applicato fuori dal modello: filesystem scrivibile limitato al checkout, processi figli controllati e policy di rete esplicita.
5. Dimostrare con test avversariali che tentativi di leggere `$HOME`, configurazioni Goose, credenziali, storage condiviso o path esterni al checkout vengono negati.
6. Verificare timeout, arresto dell'intero process group, limite output e stato incerto fail-closed.
7. Eseguire prima solo dry-run e test con fixture sintetiche.

Se Termux non può fornire un isolamento OS verificabile per il processo Goose, TAB deve restare in modalità Git-only oppure essere eseguito in un ambiente separato con un confine OS adeguato. PRoot o una working directory dedicata, da soli, non sono accettati come prova di isolamento.

## Decisione che richiede il supervisore

L'alternativa non confinata comporterebbe l'esecuzione di Goose con i permessi effettivi dell'app Termux e potenziale accesso a tutti i file e processi raggiungibili da quell'utente, non soltanto al checkout TAB. Potrebbe inoltre eseguire comandi e connessioni di rete non previsti dal task.

**Non è il percorso raccomandato.** Non verrà abilitato senza autorizzazione esplicita e informata. Anche in caso di autorizzazione, il worker dovrà mantenere branch/PR-only, timeout, limiti, audit e stop manuale; tali controlli non trasformano il processo in una sandbox.

## Stato

- [x] Finding upstream e limiti del modello di permesso documentati.
- [x] Blocco esplicito inserito nel design TAB.
- [ ] Versione e configurazione Goose locali verificate dall'utente, senza condividere segreti.
- [ ] Isolamento OS verificato oppure accettazione esplicita del rischio non confinato.
- [ ] Adapter Goose dry-run, test adversariali e review.
- [ ] Autorizzazione separata per il deployment su Termux.
