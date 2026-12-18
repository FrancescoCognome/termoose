# TermSearch — aggregazione AI e modelli

## Orchestrazione upstream attuale

`src/ai/orchestrator.js` implementa un flusso a due fasi con una sola configurazione AI (`api_base`, `api_key`, `model`):
1. **Decisione fetch:** il modello sceglie gli URL da leggere; la chiamata è JSON mode e ha un budget breve.
2. **Recupero:** il backend acquisisce gli URL selezionati tramite `batchFetch`; se non ottiene documenti, tenta i primi due risultati.
3. **Sintesi:** il modello produce testo libero; il backend calcola siti e risultati valutati.

Il flusso usa `fetch_soft_cap` e `fetch_hard_cap`, con fallback interni se i valori sono assenti. La configurazione predefinita upstream riporta `max_tokens=1200` e timeout 90 secondi. Il client OpenAI-compatible invia il payload standard messages/model/max_tokens/temperature e gestisce anche `reasoning_content` e blocchi `<think>`, ma il codice esaminato non espone parametri generici per `chat_template_kwargs`, `reasoning_format` o `reasoning_budget`.

L'API `/api/ai-summary` supporta JSON e SSE. La risposta non-streaming include summary, sites, fetchedCount, fetchedUrls, scoredResults e model. Il percorso streaming emette token/progress/step e un evento finale con siti, conteggio, risultati valutati e modello.

## Gap rispetto alla decisione Termoose

- un solo endpoint/modello AI, non un provider per ruolo;
- nessun Decision Engine d1;
- nessuna modalità Quick/Balanced/Deep;
- nessuna escalation d1 tra round;
- nessun ruolo AILO per query italiane;
- nessun ruolo Obsessive per ricerca fattuale inglese;
- nessun Qwen dedicato a estrazione/confronto/sintesi;
- output finale in testo libero, non schema JSON 1.0 validato;
- scoring corrente basato sul testo/URL, non su ID stabili di un dossier;
- nessun test dedicato all'orchestratore o alla validazione del contratto Termoose nel tree upstream esaminato.

## Decisioni Termoose registrate — non equivalgono a implementazione

- Aggregatore hybrid, priorità Balanced.
- d1-omni-600M primario e d1-3B fallback.
- AILO-152M-v2-ITA per preparazione/raffinamento query e Quick.
- Obsessive-1.7B come specialista di ricerca fattuale in inglese.
- Qwen3.5-0.8B per estrazione, confronto, verifica, conflitti e sintesi italiana.
- Schema JSON 1.0 con `direct_answer`, `key_points`, `conflicts`, `limitations` e `insufficient_evidence`.
- Reasoning Qwen attivo; budget 1536 approvato come obiettivo, non verificato come processo attivo.

## Gestione robusta dell'output

Il backend deve rifiutare output vuoti, troncati, JSON invalido, versione schema non supportata e source ID sconosciuti. Il reasoning va mantenuto separato dal contenuto destinato all'utente. Un `finish_reason=length` non può essere trattato come sintesi riuscita.

La pipeline deve poter degradare in modo esplicito: se il modello specialista non risponde, il sistema usa il fallback previsto o segnala insufficienza; non inventa evidenze né promuove automaticamente un provider cloud.