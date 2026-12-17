# TermSearch — pipeline AI e dossier evidenze

**Fonte:** `src/ai/orchestrator.js`, `src/ai/summary.js` e `src/api/routes.js` upstream, consultati il 17 dicembre 2026.

## Pipeline attuale

L'orchestratore usa un singolo endpoint e modello AI configurati.

### Fase 1 — selezione pagine
- Il prompt riceve la query e i primi 10 risultati.
- Il modello restituisce JSON con gli URL da leggere.
- Il parser filtra URL HTTP/HTTPS.
- Se la chiamata fallisce o il JSON non è valido, usa un fallback basato sui risultati iniziali.

### Fetch
Le pagine selezionate vengono recuperate tramite il fetcher protetto. I documenti leggibili passano alla fase di sintesi. La configurazione prevede limiti soft/hard per il numero di pagine.

### Fase 2 — sintesi
Il prompt riceve query, risultati/snippet, documenti recuperati e una parte limitata della sessione. Il modello produce testo libero con risposta diretta, punti elenco, citazioni inline `[F1]`/`[1]` e, se necessario, `SITES_AI`. Sono supportati streaming SSE e risposta non-streaming.

## Limiti osservati
- Un solo `api_base` e `model` nel flusso esaminato.
- Nessun routing per d1, AILO, Obsessive e Qwen.
- Nessuna validazione server-side del contratto JSON `source_ids` v1.
- Le citazioni sono identificatori posizionali, non ID stabili nel dossier.
- Il ranking usa URL citati nel testo libero e URL recuperati.
- La presenza di citazioni non dimostra da sola che ogni affermazione sia sostenuta da fonti valide.

## Contratto target delle evidenze

Il contratto concordato prevede `schema_version`, `direct_answer`, `key_points`, `conflicts`, `limitations` e `insufficient_evidence`. Ogni affermazione fattuale deve riferirsi a `source_ids` esistenti nel dossier; conflitti e insufficienza devono essere espliciti. JSON invalido, output troncato o `finish_reason=length` devono essere rifiutati.

È una decisione di progetto da implementare e testare, non una capacità del codice upstream consultato.

## Architettura multi-modello target
- d1-omni-600M: Decision Engine primario.
- d1-3B: fallback per casi complessi, conflitti, bassa confidenza o output non valido.
- AILO-152M-v2-ITA: preparazione query italiane e percorso Quick.
- Obsessive-1.7B: ricerca fattuale in inglese.
- Qwen3.5-0.8B: estrazione, confronto, verifica e sintesi in italiano.

Quick/Balanced/Deep ed escalation sono regole target, non implementate nel codice upstream esaminato.

Fonti: [orchestrator](https://github.com/DioNanos/termsearch/blob/main/src/ai/orchestrator.js), [prompt/parser](https://github.com/DioNanos/termsearch/blob/main/src/ai/summary.js), [API](https://github.com/DioNanos/termsearch/blob/main/src/api/routes.js).