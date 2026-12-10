# TAB secret triage — Termux evidence (10 dicembre 2026)

## Ambito

Verifica read-only autorizzata sul checkout `~/termoose`, usando il clone separato dell'auditor aggiornato al commit `2d5afc66431623c5525d2ecfc98782c14ec70c3f`.

Nessun valore candidato, segreto, hash/fingerprint o contenuto sensibile è riportato in questo documento.

## Risultato del triage

- Report ID: `546b7225f2e74dfb88341cdac070ea75`.
- Data report: `2026-12-10T21:36:08Z`.
- Candidati high-entropy: 134; limite 500 non raggiunto.
- I valori non sono stati inclusi nel report (`values_included=false)).
- La classificazione del contesto è euristica e non prova che un candidato sia un segreto o un falso positivo.
- Le categorie osservate includono `ambiguous-context`, `documentation-or-fixture-context` e almeno un candidato `credential-context`.

## Verifiche strutturali aggiuntive

### Workflow GitHub Actions

I candidati alle righe 5 e 7 di `.github/workflows/validate.yml` ricadono nei valori delle proprietà YAML `branches` per gli eventi `push` e `pull_request`. La verifica non ha rilevato riferimenti espliciti a `secrets.*`, `vars.*`, `github.*` o `env.*` nelle righe esaminate. La struttura è coerente con elenchi di branch/ref, quindi questi candidati sono considerati falsi positivi probabili, non credenziali confermate.

### Manifest

La riga 79 di `docs/manifest.json`, associata dal triage alla categoria `credential-context`, appartiene strutturalmente all'array top-level `documentation`, composto da stringhe descrittive. L'ispezione della struttura JSON non ha rilevato chiavi con nomi indicativi di secret, token, password, credential, API key o auth. Il controllo non ha stampato i valori.

Questo rende il candidato un probabile falso positivo dovuto al classificatore di contesto (finestra di righe adiacenti), ma non costituisce una prova crittografica o semantica che il testo sia innocuo. Nessuna allowlist è stata creata.

## Stato dell'audit

L'audit del checkout resta `blocked`:

- inventario filesystem, Git read-only, `git diff --check`, sintassi Python (74 file), sintassi JSON (17 file) e policy path: `passed`;
- secret scan: `blocked` per un file binario non sottoposto alla scansione testuale e `failed` per candidati high-entropy;
- il file `archive/recovered-2026-11-22/router-last-tested.py.gz` era stato precedentemente decompresso solo in memoria (23.356 byte, entro 1 MiB); la scansione del payload decompresso non aveva prodotto finding. L'auditor ordinario continua correttamente a segnalare che il file compresso non è stato scansionato come testo.

Il checkout aveva HEAD `f037124555822b59598aed84946e3d575c47e35b` e quattro file untracked preesistenti (`--policy`, `--repo`, `--task-ref`, `plan`), preservati. Nessuna modifica al checkout, indice Git, configurazione o dati utente.

## Invarianti

- `execution=not-performed`
- `goose=not-invoked`
- `network=not-used`
- `repository_mutations=none`

## Decisioni

1. Non sopprimere globalmente la regola high-entropy.
2. Non creare allowlist sulla sola base della classificazione euristica.
3. Trattare i candidati ambigui e quelli con contesto credenziale come non risolti finché non sia possibile una revisione semantica mirata senza esporre i valori.
4. Se un candidato viene confermato come credenziale reale, gestire la revoca/rotazione fuori dal report e senza riportare il valore.
5. Mantenere separati i finding per file binari non scansionati dai finding testuali.

Questo documento registra le evidenze del triage; non dichiara il repository privo di segreti e non apre i gate Goose o task.
