# Integrazione Notex

Notex è una dipendenza esterna indipendente: https://github.com/smallnest/notex.

Segretar IA lo distribuisce come servizio separato nativo Termux. Questo percorso non contiene il codice upstream. L'integrazione mantiene adapter, contratti e test in questa directory.

## Decisioni

- Deployment nativo Termux, loopback-only.
- Modelli, provider, credenziali e policy sono gestiti da Segretar IA.
- L'adapter non deve offrire shell arbitraria, URL arbitrarie o API distruttive agli agenti.
- La porta resta non assegnata fino al controllo live.
- Il pin upstream resta da fissare dopo build/security audit.

## Stato

Questa directory è il punto di ingresso documentale. Il client HTTP e i tool MCP non sono ancora implementati: prima occorre risolvere il build gate upstream, l'autenticazione headless e la verifica del comportamento RAG/persistenza.

Disegno completo: [../../docs/NOTEX_TERMUX_INTEGRATION_DESIGN.md](../../docs/NOTEX_TERMUX_INTEGRATION_DESIGN.md).
