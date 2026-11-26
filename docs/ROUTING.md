# Routing e Decision Engine

## Obiettivo

Il routing gestisce modello, strategia, preset, strumenti, retry, escalation, supervisione e stop; non si limita alla categoria della richiesta.

## Ruolo di d1

d1 è il decisore trasversale preferito quando accuratezza/tempo/RAM lo giustificano. Le decisioni devono essere tipizzate e limitate a opzioni ammesse: intento, specialista, necessità di tool, modalità singola/sequenziale/Council, preset, budget, lingua, retry, escalation e verifica aggiuntiva.

## Limiti documentati

I test storici del 22 novembre indicano che d1-omni-600M è promettente per intenti chiari, ma non affidabile per decisioni binarie delicate (rischio, conferma, azione e complessità). Non deve autorizzare operazioni né sostituire le guardie.

Un test su d1-3B Q8_0 ha mostrato risultati migliori su criteri espliciti, ma costo RAM incompatibile con MiniCPM simultaneo nelle condizioni misurate. Ripetere il test prima di promuoverlo.

## Ciclo decisionale

1. Ricevere richiesta e contesto minimo.
2. Applicare controlli deterministici e policy.
3. Ottenere classificazione d1, se pertinente.
4. Se confidenza bassa o output fuori schema: fallback sicuro.
5. Selezionare modello e preset.
6. Eseguire il compito.
7. Verificare con evidenze esterne al giudizio testuale del modello.
8. Se fallisce, valutare retry, cambio strategia, decomposizione, modello alternativo, review/Council o stop.
9. Verificare nuovamente.
10. Registrare decisione, risultato, latenza e risorse.

## Gerarchia

- Livello 0: sicurezza e autorizzazioni deterministiche.
- Livello 1: classificazione rapida con d1-600M solo per decisioni validate.
- Livello 2: decisioni incerte con modello più capace, se risorse disponibili.
- Livello 3: valutazione complessa con senior/Council/supervisore.
- Livello 4: esecuzione e verifica con tool e controlli deterministici.

## Modalità

- **Shadow:** registra cosa avrebbe deciso d1 senza cambiare routing; documentata come attiva nella fotografia storica.
- **Active:** modifica routing solo per decisioni validate e con fallback.
- **Fallback:** percorso conservativo se d1 è indisponibile, malformato o incerto.

## Metriche

Registrare token, modello, preset, lingua, confidenza, scelta, latenza, tempo caricamento, RAM picco, chiamate, retry, esito verificato, escalation e costo per task riuscito.

Non confondere `decisions.json` dei benchmark con `logs/decisions.jsonl` dello shadow log.

## Regola

d1 seleziona strategie da un catalogo finito e versionato; non genera policy, comandi privilegiati o autorizzazioni.