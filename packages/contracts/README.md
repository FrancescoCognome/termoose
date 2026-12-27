# Contratti condivisi

Gli schemi JSON versionati e gli esempi interoperabili vivono qui.

## Layout

- `v1/*-v1.schema.json`: JSON Schema Draft 2020-12 per la prima versione dei contratti.
- `v1/examples/valid/`: esempi che devono essere accettati.
- `v1/examples/invalid/`: esempi che devono essere rifiutati.
- `docs/CONTRACTS.md`: semantica, compatibilità, mapping ai componenti e lacune.

I contratti TAB PR cluster sono proposte mock/offline aggiunte in `v1/tab-pr-cluster-request-v1.schema.json` e `v1/tab-pr-cluster-receipt-v1.schema.json`, con esempi validi/non validi. Non sono consumati da un runtime e non autorizzano operazioni.

I contratti v1 sono proposte finché un adapter reale non li produce e un consumer indipendente non li valida. Non spostare o rinominare lo schema TermSearch esistente senza una migrazione separata dei riferimenti.

Esegui `python scripts/validate_repo.py` dalla radice per validare schemi ed esempi. La CI esegue lo stesso controllo.
