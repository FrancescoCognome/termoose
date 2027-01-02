# Configurazioni provider

Default non segreti e schemi dei provider. Le API key devono provenire da variabili d'ambiente o file locali esclusi da Git.


## Goose locale autenticato

Il file `kai_router.example.json` è un esempio per Goose 1.6.0 e il router mantenuto. Imposta `requires_auth: true` e dichiara `api_key_env: KAI_ROUTER_KEY`; il valore della variabile non deve comparire nel file JSON.

Il router mantenuto può essere avviato dalla root del repository con `python -m apps.router`. Richiede `KAI_ROUTER_KEY` valorizzata con almeno 32 caratteri ASCII senza spazi. La stessa variabile deve essere disponibile al processo Goose, perché Goose la usa come API key del custom provider. Il router non genera, salva o stampa il token.

Il cloud è disattivato per impostazione predefinita. `KAI_CLOUD=1` e `GROQ_API_KEY` abilitano la route, ma l'egress resta bloccato con `503 PII_GATE_UNAVAILABLE` finché non viene iniettato un `CloudPIIGate` fidato. Il comportamento cloud non protetto precedente è disponibile soltanto con l'opt-in esplicito `KAI_ALLOW_UNPROTECTED_CLOUD_EGRESS=1`; non è una protezione PII e non va usato in nuove configurazioni. Non copiare segreti in questo repository: usare un file locale fuori dal checkout con permessi restrittivi o un meccanismo di secret injection.

Questo entrypoint avvia l'applicazione mantenuta sotto `apps/router/`; non è un sostituto drop-in del router storico `~/kai-ecosystem/scripts/router.py`. Non usarlo per sostituire il servizio attivo prima del completamento dell'audit di compatibilità e di un deployment rehearsal approvato.
