# TAB Workspace MCP — capability filesystem circoscritta

**Data:** 7 dicembre 2026  
**Codice:** `coordination/worker/workspace_mcp.py`  
**Test:** `tests/coordination/test_workspace_mcp.py`

## Scopo

Il modulo implementa un server MCP su STDIO/JSON-RPC per fornire a Goose un insieme ristretto di operazioni sui file di una singola workspace TAB. È il componente di capability filesystem previsto dalla revisione del gate task reale.

L'implementazione è autonoma e testata, ma in questa tranche **non è ancora registrata nel profilo temporaneo Goose** e non viene invocata dall'executor. Il gate `GOOSE_EXECUTION_GATE_PASSED` resta chiuso.

## Strumenti esposti

| Tool | Funzione | Limiti |
|---|---|---|
| `list_directory` | Elenca file e directory visibili | Solo scope di lettura; massimo 500 elementi |
| `read_file` | Legge testo UTF-8 | Scope locale, massimo 64 KiB per chiamata |
| `write_file` | Crea/sostituisce un file | Intersezione fra allowlist locale e scope del task; scrittura atomica |
| `create_directory` | Crea una directory privata | Solo directory contenute nello scope effettivo |
| `delete_file` | Elimina un file regolare | Intersezione fra allowlist locale e scope del task |

Non sono esposti strumenti shell, subprocess, Git, rete, HOME, policy, processi, Android, ADB/rish, installazione pacchetti o esecuzione di codice.

## Configurazione fidata

Il server viene avviato con un file JSON assoluto, privato e fuori dalla workspace. Lo schema ammesso è:

```json
{
  "workspace_root": "/path/to/private/workspace",
  "local_include": ["src/*.py", "src/**/*.py"],
  "task_include": ["src/*.py"],
  "denied_paths": ["src/private/**"],
  "max_file_bytes": 1048576,
  "max_files": 5000,
  "max_total_bytes": 52428800
}
```

I valori effettivi devono essere generati dall'executor dopo aver caricato la LocalPolicy esterna al checkout e validato il task. Non devono essere copiati dal payload remoto senza validazione. `local_include` controlla la lettura; la scrittura richiede contemporaneamente un match di `local_include` e `task_include`, senza match in `denied_paths`.

Il file di configurazione non deve contenere token, chiavi API, segreti provider o credenziali.

## Controlli implementati

- Path relativi soltanto; rifiuto di path assoluti, traversal, backslash, componenti riservati e profondità eccessiva.
- Apertura della root e dei discendenti tramite directory descriptor e flag no-follow; symlink e componenti non-directory rifiutati.
- Rifiuto di symlink, hardlink, file speciali, directory/file non posseduti dall'UID corrente, permessi non privati e mount/device diversi.
- Rifiuto di `.git` e protezione dei nomi temporanei interni.
- Limiti per dimensione file, numero file, byte complessivi, profondità e numero directory.
- Scrittura tramite file temporaneo esclusivo, flush/fsync e rename atomico; una collisione sul nome temporaneo non rimuove il file preesistente.
- Configurazione privata, bounded, senza chiavi JSON duplicate e verificata contro sostituzioni durante la lettura.
- Protocollo MCP limitato a initialize, ping, tools/list e tools/call; negozia le versioni 2024-11-05 e 2025-03-26, risponde con method-not-found a server/discover per consentire il fallback Goose e ignora le notification senza effetti mutativi.

## Limiti di sicurezza

Questo server non è una sandbox OS. Il processo MCP resta nello stesso UID Termux e i controlli sono applicativi. Directory descriptor, no-follow, scope e limiti riducono la superficie esposta all'agente, ma non impediscono a un processo compromesso con lo stesso UID di accedere ad altri file o processi.

La capacità non va attivata finché:
1. l'executor non genera il file di configurazione da LocalPolicy e task validati;
2. il profilo task Goose non abilita esclusivamente questa estensione, mantenendo Developer, Extension Manager e altre estensioni non necessarie disabilitate;
3. il provider task non è configurato attraverso un percorso fidato senza importare segreti personali nel profilo Goose;
4. i test di integrazione dimostrano che Goose modifica soltanto fixture sintetiche nella workspace;
5. la review cumulativa non lascia finding bloccanti aperti.

## Test

La suite `tests/coordination/test_workspace_mcp.py` verifica scope, traversal, symlink/hardlink, limiti, configurazione, collisioni temporanee, protocollo STDIO e assenza di mutazioni da notification. La suite non avvia Goose e non modifica il dispositivo.

## Riferimenti

- [Revisione del gate task reale](TAB_REAL_TASK_EXECUTION_GATE_REVIEW_2026-12-07.md)
- [Goose — custom extensions](https://goose-docs.ai/docs/tutorials/custom-extensions/)
- [Goose — extension configuration](https://goose-docs.ai/docs/guides/config-files/)
