# Conversation Manager, chat fork e LLM Council

**Stato:** PROPOSTA

## Obiettivo

Consentire ai modelli di collaborare e alle conversazioni di ramificarsi senza perdere tracciabilità, isolamento del contesto o controllo dei costi. Capacità architetturale concordata; non risulta implementata nella baseline del 22 novembre 2026.

## Conversation Manager

La conversazione è un grafo di sessioni e attività correlate. Ogni fork registra almeno:
- ID conversazione padre e fork;
- obiettivo e istruzioni;
- modello, preset e versione;
- contesto ereditato e aggiuntivo;
- lingua e formato;
- messaggi, fonti e risultati;
- token, latenza e risorse;
- stato, verifica ed esito.

Un fork può terminare, essere sospeso/ripreso, produrre risultati parziali, generare altri fork e restituire un risultato alla chat padre.

## Isolamento contesto

Non ereditare tutta la cronologia. Passare solo obiettivo, vincoli, dati necessari, risultato atteso, fonti indispensabili e autorizzazioni pertinenti. Non propagare segreti o contesto personale non necessario.

## Comunicazione tra modelli

Messaggi strutturati con mittente/destinatario, task ID, tipo, lingua, payload, riferimenti/fonti, stato e scadenza. Il protocollo è indipendente dalla lingua del contenuto; JSON è una possibile forma di trasporto, schema da versionare.

## Council Manager

Attivare Council quando complessità, incertezza o rischio giustificano il costo:
- **Parallel:** contributi indipendenti.
- **Sequential:** passaggio del risultato tra modelli.
- **Debate:** critica e confronto esplicito.
- **Review:** un modello produce, un altro verifica.
- **Specialist:** partecipanti con compiti distinti.
- **Consensus:** giudizi indipendenti confrontati, senza assumere che la maggioranza sia corretta.

d1 può coordinare necessità, partecipanti, modalità, turni, lingua, budget, prove aggiuntive, escalation e stop. Non è automaticamente capace di valutare la correttezza sostanziale di ogni contributo.

## Regola anti-falso-consenso

Il consenso non dimostra la verità. I modelli possono condividere bias, dati o errori. Preferire contributi indipendenti, fonti verificabili e test.

## Costi

Task semplice: singolo modello o script. Council, fork multipli e debate non sono default; d1 deve giustificarli rispetto a latenza, token e RAM.