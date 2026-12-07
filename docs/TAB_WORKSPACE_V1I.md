# TAB V1-I — baseline manifest e rilevamento modifiche workspace

**Stato:** aggiunge un manifest privato dei blob iniziali e una funzione read-only per rilevare file added/modified/deleted. Non esegue codice e non crea commit.

## Manifest

Durante `create_workspace`, per ogni blob vengono calcolati SHA-256, dimensione e bit eseguibile. Il sidecar JSON:
- usa schema `TAB-workspace-manifest-v1`;
- registra task ID, source commit, expected base, conteggio file e byte;
- contiene path, SHA-256, size ed executable per ogni file;
- viene scritto in modo esclusivo, con permessi 0600, sotto `.git/tab-workspaces/<workspace>.manifest.json`;
- il digest SHA-256 del payload viene restituito nella `WorkspaceReceipt`.

Il manifest è separato dalla snapshot e non viene inserito nel contenuto di progetto.

## Diff

`inspect_workspace_changes(workspace, manifest_path, expected_manifest_sha256=...)`:
- verifica il digest del manifest rispetto al valore conservato dal chiamante locale;
- valida schema, chiavi duplicate, identità, path, hash, conteggi e dimensioni;
- percorre la workspace senza seguire symlink;
- rifiuta symlink, hardlink, file speciali, ownership/perms non privati, path non validi e limiti superati;
- calcola SHA-256 dei file correnti e restituisce tuple ordinate `added`, `modified`, `deleted` e `changed_paths`.

Il diff è deterministico e non usa Git metadata dentro la workspace. La funzione è read-only e non esegue script.

## Limite di fiducia

Il digest atteso deve essere conservato dal chiamante fidato. Questo rileva alterazioni del sidecar rispetto al receipt, ma non crea un confine contro un processo ostile eseguito con lo stesso UID: il gate OS Goose resta necessario. Non inserire segreti nel manifest.

## Test

I test verificano snapshot invariata, diff di file aggiunti/modificati/eliminati, rifiuto symlink/hardlink e manifest alterato. I test restano sintetici su filesystem temporaneo.

## Non incluso

Nessuna integrazione nel lifecycle plan/claim, nessun runner statico, nessun commit/push/PR, nessun polling e nessuna invocazione Goose. Il cleanup supervisionato delle workspace rimane da progettare.
