# TAB V1-J — registry di controlli statici trusted

**Stato:** implementata una registry di controlli built-in read-only. Nessuno script o programma del task viene eseguito.

## Controlli supportati

- `workspace-integrity`: verifica manifest e filesystem tramite V1-I.
- `path-scope`: applica la congiunzione tra include locale e include task; qualsiasi exclude prevale.
- `python-syntax`: usa `tokenize.detect_encoding` e `compile` per verificare la sintassi dei soli file Python aggiunti/modificati.
- `json-syntax`: parsing JSON UTF-8 rigoroso, chiavi duplicate e costanti non standard rifiutate.

Limiti statici: massimo 1 MiB per file sorgente e 10 MiB complessivi per Python/JSON analizzati; limiti workspace separati e forniti dal chiamante locale entro hard cap. Il parser non esegue il codice compilato. Non sono invocati shell, subprocess, script repository, test suite o tool remoti.

## Policy e fail-closed

La policy locale deve rendere obbligatori `workspace-integrity` e `path-scope`. Il task non può rimuoverli. Ogni check approvato privo di implementazione trusted (ad esempio `repository-validation`) è marcato `blocked`: non viene sostituito eseguendo script omonimi dal repository.

Se integrity fallisce, scope e parser vengono skipped. Se scope fallisce, i parser vengono skipped. Il report usa fase `checks`, esito passed/failed/blocked e riepiloghi bounded; mantiene `execution=not-performed` e `goose=not-invoked`. La persistenza del report è opzionale e locale.

## Limiti

`compile` e il parser JSON sono eseguiti nel processo worker; input e byte sono limitati, ma non esiste ancora un isolamento OS o un hard CPU timeout per i parser. Non eseguire questo layer come se fosse una sandbox contro un parser exploit. Nessuna scansione segreti dedicata, nessun runner di comandi, test dinamici, commit, push, PR o polling.

## Test

`tests/coordination/test_static_checks.py` verifica sintassi valida/invalid, JSON duplicate-key rejection, scope gate, check non implementato bloccato, persistenza report e assenza di esecuzione del codice Python.

## Prossimo gate

Collegare la registry al lifecycle supervisionato, poi implementare un secret scanner dedicato e test sintetici end-to-end. Nessuna invocazione Goose finché il gate OS non è superato.


## Task contract

`requested_checks` è una lista di ID (`[a-z][a-z0-9_-]{0,63}`), non una lista di comandi. Il core e lo schema rifiutano stringhe come `python scripts/validate_repo.py`. Il template usa `python-syntax` e `json-syntax`; la LocalPolicy aggiunge comunque i required checks non sopprimibili.


## Addendum V1-M — secret scan required

La registry è stata estesa in V1-M con `secret-scan`, che deve essere required dalla LocalPolicy insieme a `workspace-integrity` e `path-scope`. Vedi `TAB_SECRET_SCAN_V1M.md` per regole, redazione e limiti. Il check non è esaustivo e non sostituisce un gate di pubblicazione.
