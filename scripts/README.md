# Codice Segretar IA

Il codice recuperato dalle conversazioni è conservato inizialmente in `archive/recovered-2026-11-22/`. Non è stato promosso automaticamente a codice operativo: router e agenda hanno avuto patch successive, e lo stato live del telefono non è stato ancora confrontato.

## Organizzazione prevista

- `router/`: router HTTP, routing d1, provider remoti, fallback e policy.
- `agenda/`: adapter calendario Android e Mindwtr.
- `models/`: launcher, stop script, template e test per modelli.
- `goose/`: profili e wrapper di Segretar IA per Goose.
- `lib/`: funzioni comuni, configurazione, logging e controlli.
- `tests/`: test automatici, fixture sintetiche e regressioni.

I percorsi sopra sono una proposta di struttura, non directory operative già presenti.

## Regola

Prima di creare una versione attiva, confrontare gli snapshot archiviati con i file effettivi in Termux. Promuovere un componente per volta, con test e rollback.

## Validazione del repository

Il workflow GitHub Actions `.github/workflows/validate.yml` viene eseguito sui push a
`main`, sulle pull request verso `main` e manualmente.

Controlla sintassi JSON/YAML, validità degli schemi JSON Draft 2020-12, percorsi del
manifest, link Markdown locali, sintassi Python e sintassi Bash. Non esegue script
Termux, non contatta server di modelli e non modifica il dispositivo.

Esecuzione locale dalla radice del repository:

```bash
python -m pip install PyYAML jsonschema
python scripts/validate_repo.py
```


## TAB Read-Only Auditor deployment

- `tab_auditor_deploy.py`: verifica read-only dei pin Git e stampa il piano dry-run; non installa.
- `tab_auditor_install.py`: installa esplicitamente il bundle manifestato in una nuova directory versionata sotto `$HOME`, con directory 0700, file 0600, verifica dei Git blob prima e dopo la scrittura e rifiuto dell'overwrite.
- L'installer non attiva la versione, non modifica configurazioni o checkout, non invoca Goose e non esegue task.
- Il manifest e gli strumenti di deployment sono sul branch di lavoro; il commit indicato da `source_commit` contiene invece i soli moduli runtime pin-nati. Per il dry-run/install occorre quindi usare un clone sul branch che contiene manifest e script, senza fare checkout del commit runtime pin-nato.
