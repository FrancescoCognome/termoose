# Deployment Termux

Target primario di deployment. Le procedure saranno suddivise per responsabilità:

- `install/`: preflight e installazione iniziale;
- `update/`: aggiornamento con backup e controllo versione;
- `health/`: verifiche non distruttive e diagnostica;
- `rollback/`: ripristino della versione precedente.

Ogni procedura dovrà essere idempotente dove possibile, esplicitare le modifiche, verificare gli esiti e non contenere segreti. Nessuno script di deployment operativo viene introdotto in questa tranche.
