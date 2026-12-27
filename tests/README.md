# Test

- `unit/`: test isolati di funzioni e moduli;
- `integration/`: test tra componenti con servizi mock o fixture controllate;
- `fixtures/`: input sintetici e risposte riproducibili.

I test non devono usare credenziali reali, dati personali, calendari o task dell'utente. Ogni test che richiede rete o dispositivo deve essere esplicitamente marcato e separato dalla CI ordinaria.

- `router/`: fixture offline sulla ricostruzione congelata del router; non avvia servizi né accede a Termux. Vedere `tests/router/README.md`.
