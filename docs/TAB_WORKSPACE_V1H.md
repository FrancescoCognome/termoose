# TAB V1-H — workspace snapshot senza checkout

**Stato:** implementata una primitiva non esecutiva che materializza un commit Git in una directory privata esterna al checkout. Non è collegata al lifecycle CLI e non autorizza runner o Goose.

## Contratto

API: `create_workspace(repository, task_id, source_commit, expected_base, ...)`.

- Richiede un checkout dedicato con `.git` reale, posseduto dall'UID corrente e non scrivibile da gruppo/altri.
- Verifica che i due commit siano identificatori completi e che `source_commit` discenda da `expected_base`.
- Legge l'albero Git con `git ls-tree` e i contenuti tramite `git cat-file --batch`, senza `checkout`, `worktree` o `git archive`.
- Copia i blob sotto `.git/tab-workspaces/<task-id>.<random>/`, directory 0700, file 0600 o 0700 se eseguibili.
- Non crea una directory `.git` nella workspace, remote, branch, hook o configurazioni.
- Non esegue file, script, hook, filtri, submodule o comandi provenienti dal task.

## Rifiuti fail-closed

- Tree entry non blob regolari: symlink (120000), submodule (160000) e mode non supportati.
- Path assoluti, non UTF-8, traversal, backslash, componenti vuote/dot e qualsiasi componente `.git`.
- Duplicati, collisioni file/directory, blob non coerenti con il tree.
- Superamento dei limiti configurati di numero file, byte complessivi, path e timeout delle operazioni Git.
- Directory `.git` o `tab-workspaces` non reali, non possedute dall'utente o con permessi non privati.

Il contenuto viene copiato direttamente dagli oggetti Git: gli attributi `export-ignore` e `export-subst` non possono alterare la snapshot. I test includono una fixture `export-ignore` per proteggere questa proprietà.

## Limiti di sicurezza

Questa è una snapshot filesystem, **non una sandbox OS**. Non limita processi, syscall, rete o accesso alle risorse Android. I file eseguibili mantengono soltanto il bit eseguibile; nessuno viene lanciato. La funzione non crea branch né consente commit/push dalla workspace. Non è ancora integrata in planning/claim/report e non effettua cleanup automatico delle workspace completate: la rimozione va progettata come recovery supervisionato.

## Test

`tests/coordination/test_workspace.py` verifica snapshot immutabile rispetto al working tree, assenza di `.git`, permessi privati, rifiuto symlink e traversal, ancestry, limiti file/byte e lettura diretta dei blob indipendente dagli attributi archive.

## Prossimo gate

Prima di collegare la workspace al lifecycle: testare il modulo sulla CI head esatta, progettare cleanup/recovery e creare un adapter Git separato per modifiche/commit. Il runner resta assente; Goose resta bloccato dal gate OS.
