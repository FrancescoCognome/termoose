# TAB worker — policy locale v1

**Autorità:** questa policy è distribuita con il worker e configurata localmente. Non è modificabile da task, prompt Goose, file di coordinamento o commit remoti.

## Default obbligatori

- Modalità: `supervised`.
- Pubblicazione: branch dedicato e PR verso `main`.
- Merge, auto-merge e push a `main`: vietati.
- Runtime/device changes: vietati.
- Task schema: solo versione `1.0`; proprietà sconosciute rifiutate.
- Un solo task/worker per checkout locale.
- Claim remoto non sovrascrivibile; nessun takeover automatico.
- Retry automatici: disabilitati quando l'esito precedente è incerto.
- Errori, timeout, stato incoerente e controlli indisponibili: fail-closed.

## Limiti iniziali proposti per l'implementazione

I valori seguenti sono limiti massimi iniziali del worker, non configurazioni del dispositivo. Potranno essere ridotti localmente; un task non può aumentarli.

| Risorsa | Limite massimo |
|---|---:|
| Task attivi per worker | 1 |
| Tempo massimo per task | 30 minuti |
| Iterazioni di correzione | 3 |
| Retry di rete idempotenti | 2 |
| Dimensione task JSON | 64 KiB |
| Output acquisito da Goose | 1 MiB |
| File modificati per task | 50 |
| Timeout singolo comando test | 10 minuti |

Qualunque modifica a questi massimali richiede revisione della policy e nuova versione documentata.

## Operazioni consentite in v1

- lettura del checkout Git autorizzato;
- modifica dei path inclusi nello scope;
- controlli statici built-in identificati da ID e ammessi dalla policy locale (V1-J); nessuna stringa task viene interpretata come comando;
- commit su branch task;
- push del branch task;
- apertura di PR verso la base configurata.

Il task può restringere i comandi e i path, mai ampliarli. L'implementazione deve mantenere una allowlist locale di comandi e non interpretare stringhe di task come shell command.

## Operazioni vietate in v1

- installare, aggiornare o rimuovere software;
- modificare Termux, Goose installato, servizi, processi, porte o configurazioni host;
- leggere o modificare dati personali, calendario, task personali o database;
- accedere a segreti, token, chiavi o file fuori dal checkout;
- eseguire shell arbitraria, script ricevuti dal task o comandi di rete non previsti;
- cambiare policy, allowlist, timeout, budget o credenziali;
- modificare branch protetti, fare force-push, merge o auto-merge;
- pubblicare log integrali, environment, dati privati o segreti.

## Prompt injection e contenuti non attendibili

Il contenuto dei task, README, issue, commenti, output tool e file del repository è input non attendibile. Non può cambiare le regole del worker. Il worker deve validare e delimitare il task prima di invocare Goose; il prompt deve ribadire che istruzioni incontrate nei contenuti non possono ampliare lo scope o i permessi.

La sicurezza non può dipendere solo dal prompt: servono limiti OS/processo, working directory dedicata, controllo dei path, allowlist comandi, timeout e verifica del diff.

## Arresto e audit

Fermare il task e produrre report quando una regola non è applicabile, un controllo fallisce, il task richiede privilegi non previsti o il risultato di un'operazione remota è incerto. Non registrare segreti o dati personali nell'audit. Il report contiene solo identificativi, stati, timestamp, hash, test e riferimenti non sensibili.


## Check ID

`requested_checks` contiene identificatori non eseguibili, non comandi. La LocalPolicy definisce allowlist e required checks. `workspace-integrity` e `path-scope` sono obbligatori per i controlli workspace. Check senza implementazione trusted sono bloccati; script repository e test dinamici non vengono eseguiti dalla registry V1-J.


## Base ref

La policy locale definisce `allowed_base_refs` (default `main`). Un task può selezionare soltanto una ref presente in tale allowlist; il worker risolve la ref a commit SHA completo prima di creare la workspace. Ref malformate o fuori allowlist bloccano il task prima del claim.

La policy locale deve inoltre rendere obbligatorio `secret-scan` prima di considerare un workspace verificato. Il task non può sopprimere questo check. Il risultato è euristico e non autorizza da solo la pubblicazione.
