# Codice Termoose

Il codice recuperato dalle conversazioni è conservato inizialmente in `archive/recovered-2026-11-22/`. Non è stato promosso automaticamente a codice operativo: router e agenda hanno avuto patch successive, e lo stato live del telefono non è stato ancora confrontato.

## Organizzazione prevista

- `router/`: router HTTP, routing d1, provider remoti, fallback e policy.
- `agenda/`: adapter calendario Android e Mindwtr.
- `models/`: launcher, stop script, template e test per modelli.
- `goose/`: profili e wrapper Termoose per Goose.
- `lib/`: funzioni comuni, configurazione, logging e controlli.
- `tests/`: test automatici, fixture sintetiche e regressioni.

I percorsi sopra sono una proposta di struttura, non directory operative già presenti.

## Regola

Prima di creare una versione attiva, confrontare gli snapshot archiviati con i file effettivi in Termux. Promuovere un componente per volta, con test e rollback.