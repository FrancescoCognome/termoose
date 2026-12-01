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

## Profilo Goose dedicato: mitigazione, non sandbox

La documentazione upstream descrive alcune leve utili per preparare un profilo TAB separato, ma nessuna di esse dimostra da sola un confine OS:

- `GOOSE_PATH_ROOT` consente di spostare config, data e state di Goose sotto una directory dedicata. È utile per evitare di riutilizzare la configurazione personale, ma non limita i permessi filesystem del processo.
- Le estensioni sono configurate in `config.yaml`; il Developer Extension risulta abilitato per default nella documentazione upstream e fornisce file editing e shell.
- L'Extension Manager può scoprire e abilitare estensioni durante la sessione; per un profilo TAB ristretto deve essere disabilitato insieme al Developer Extension, salvo prova contraria nella versione effettivamente installata.
- `available_tools` permette di filtrare i tool esposti da una singola estensione. È una riduzione della superficie di capacità, non un isolamento dei processi o del filesystem.
- Un profilo TAB dovrebbe avere directory `GOOSE_PATH_ROOT` propria, nessuna copia di `secrets.yaml` o della configurazione personale, Developer ed Extension Manager disabilitati e soltanto estensioni MCP dedicate con strumenti allowlist. Questa configurazione resta una difesa in profondità e va verificata sulla versione locale.

Fonti upstream consultate il 28 novembre 2026:
- Configurazione e `GOOSE_PATH_ROOT`: https://goose-docs.ai/docs/guides/config-files/ e https://goose-docs.ai/docs/guides/environment-variables/
- Developer Extension e default enabled: https://goose-docs.ai/docs/mcp/developer-mcp/
- Extension Manager: https://goose-docs.ai/docs/mcp/extension-manager-mcp/
- Tool filtering `available_tools`: https://goose-docs.ai/docs/guides/config-files/
- Comandi di ispezione `goose --version` e `goose info`: https://goose-docs.ai/docs/guides/goose-cli-commands/

Per l'inventario iniziale sul dispositivo usare soltanto `goose --version`, `command -v goose` e `goose info`. Non condividere l'output grezzo di `goose info -v`: la modalità verbose può mostrare variabili d'ambiente e valori di configurazione. Prima di ogni raccolta successiva, verificare e minimizzare l'output localmente.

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


## Chiarimento — gate per modalità operative (29 novembre 2026)

Il gate di questo documento si applica all'**invocazione automatica di Goose da TAB su task remoti**, non al completamento del percorso TAB Git-only e non trasforma l'uso manuale di Goose da parte dell'utente in un deployment TAB.

- TAB Git-only può proseguire senza runner e senza esecuzione di codice task, mantenendo i controlli locali già previsti.
- Goose manuale resta un'attività distinta, sotto responsabilità diretta dell'utente; profilo separato e tool allowlist riducono la superficie ma non costituiscono isolamento OS.
- TAB non può invocare automaticamente Goose finché il confine OS e i test avversariali elencati sopra non sono superati.

Le prove indipendenti del 29 novembre escludono `unshare` come meccanismo disponibile nel contesto Termux testato. Non sostituirlo con PRoot, directory dedicate o approval modes come se fornissero garanzie equivalenti. Per la roadmap e la valutazione delle alternative, vedere [TAB_EXECUTION_TRUST_MODEL.md](TAB_EXECUTION_TRUST_MODEL.md).


## Stato del codice TAB (1 dicembre 2026)

La PR #74 contiene un prototipo Goose, ma il percorso è hard-disabled: la policy locale rifiuta allow_goose_execution=true e i metodi di preflight/esecuzione falliscono prima di avviare subprocess. Questo gate di codice è una misura temporanea e non sostituisce l'isolamento OS richiesto sopra. Non è avvenuta alcuna invocazione Goose né esecuzione di task remoti. La PR #74 resta draft; il bootstrap ufficiale Termux nel profilo Android secondario ID 10 è bloccato. Nessun deployment o autorizzazione è implicito.


Il comando TAB CLI execute è inoltre uno stub fail-closed: termina prima di caricare la policy locale, aprire il checkout o costruire il trasporto Git. Il prototipo non è quindi invocabile tramite il normale entrypoint TAB; il codice interno mantiene guardie ridondanti prima di qualunque subprocess.
