# TermSearch — architettura e stato effettivo

**Baseline upstream ispezionata:** `DioNanos/termsearch` @ `21d9758e253f1ff9d7c5943e1935b453e5e61cf3`, package `0.3.16`.

## Confine di progetto

TermSearch è un sottoprogetto esterno con repository e lifecycle propri. Termoose lo integra tramite adapter e configurazioni esplicite; non deve copiare o sostituire l'upstream senza una decisione specifica. Le modifiche all'applicazione vanno sviluppate nel repository TermSearch, mentre Termoose conserva architettura d'integrazione, contratti, decisioni e verifiche.

## Componenti presenti nel ref esaminato

| Area | Componenti | Capacità osservata |
|---|---|---|
| Server | `src/server.js`, `src/api/routes.js` | Express, middleware, API HTTP |
| Configurazione | `src/config/defaults.js`, `manager.js` | Default, file locale, override ambiente |
| Search | `src/search/engine.js`, `providers/*` | Fan-out, merge, ranking per diversità, cache e stato provider |
| Cache | `src/search/cache.js` | Cache L1 in memoria e L2 su disco |
| Fetch | `src/fetch/document.js` | Fetch singolo/batch, estrazione testuale, helper scan sito |
| Sicurezza fetch | `src/fetch/ssrf-guard.js` | Controllo URL, DNS collegato alla connessione, redirect con nuova validazione |
| AI | `src/ai/orchestrator.js`, `summary.js` | Selezione URL in fase 1, fetch, sintesi in fase 2 |
| Client AI | `src/ai/providers/openai-compat.js` | OpenAI-compatible e ramo Anthropic, streaming, separazione reasoning/content |
| Funzioni specialistiche | `src/social/*`, `src/torrent/*`, `src/profiler/*` | Scraper dedicati a domini specifici, non crawler web general-purpose |
| Frontend | `frontend/dist/*` | SPA vanilla HTML/CSS/JS |

Il package dichiara Node.js ≥18, `type=module`, Express `^4.18.2` come unica dipendenza diretta e script `node --test`. Il tree upstream include due file di test: `test/host-guard.test.js` e `test/ssrf-guard.test.js`. Non risultano nel tree test specifici per crawling, estrazione, orchestratore AI o contratto JSON Termoose.

## Pipeline attuale

1. Il motore interroga i provider abilitati e combina i risultati.
2. La cache evita richieste duplicate e conserva risultati/documenti.
3. Il flusso AI opzionale decide quali URL leggere.
4. Il fetcher acquisisce un numero limitato di documenti tramite il trasporto protetto.
5. Il modello produce una sintesi in testo libero.
6. L'API restituisce summary, siti, numero/URL recuperati, risultati valutati e modello; in streaming emette token, progress, step, error e done.

La pipeline è già utile come base, ma non equivale ancora all'architettura Termoose concordata per ruoli multipli e dossier strutturato.

## Architettura obiettivo Termoose — non implementata

- **Hybrid aggregator**, priorità iniziale **Balanced**.
- **d1-omni-600M** come Decision Engine primario; **d1-3B** come fallback/escalation.
- **AILO-152M-v2-ITA** per preparazione/raffinamento query e percorso Quick.
- **Obsessive-1.7B** come specialista di ricerca fattuale in inglese.
- **Qwen3.5-0.8B** per estrazione, confronto, verifica, conflitti e sintesi italiana.
- Dossier delle evidenze con ID stabili, provenienza e deduplicazione che conserva tutte le fonti.
- Contratto JSON 1.0 validato server-side.
- Profili Quick/Balanced/Deep e policy di escalation con limiti deterministici.

Nessuna di queste componenti va dichiarata integrata finché non esistono codice, test e verifica del runtime.

## Stato dei modelli

- Qwen3.5-0.8B Q4_0: test storico riuscito con reasoning budget 512; budget 1536 approvato come obiettivo, ma il tentativo di riavvio fallì per porta 8093 occupata. Stato runtime attuale non noto.
- AILO-152M-v2-ITA: non installato nella verifica del 25 novembre 2026.
- Obsessive-1.7B: non installato nella verifica del 25 novembre 2026.
- d1-omni-600M e d1-3B: ruoli architetturali decisi; nessuna integrazione d1 nel codice upstream ispezionato.

## Provenienza del controllo

Il branch upstream `main` punta al commit `21d9758e253f1ff9d7c5943e1935b453e5e61cf3` (commit del 11 giugno 2026); `package.json` dichiara `0.3.16`. I file chiave controllati sono `src/search/engine.js`, `src/fetch/document.js`, `src/fetch/ssrf-guard.js`, `src/api/routes.js`, `src/config/defaults.js` e `src/ai/orchestrator.js`. Il controllo è repository-side: non prova che il checkout Termux coincida con quel ref.