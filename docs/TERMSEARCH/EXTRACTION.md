# TermSearch — estrazione e dossier delle evidenze

## Stato attuale upstream

Il fetcher converte la pagina in testo tramite `stripHtml`, estrae un titolo con `extractTitle` e restituisce `{url,title,content,status}`. Il contenuto viene troncato per evitare input eccessivi. La cache documentale conserva il risultato per un periodo limitato.

Questo è sufficiente per un prototipo di AI summary, ma non basta per attribuire in modo stabile ogni affermazione a una fonte precisa.

## Contratto obiettivo Termoose — PROPOSTA TECNICA

Ogni documento recuperato dovrebbe essere normalizzato in un record con almeno:

| Campo | Significato |
|---|---|
| `evidence_id` | ID stabile, non dipendente dall'ordine della lista |
| `requested_url` | URL originariamente richiesto |
| `final_url` | URL finale dopo redirect |
| `canonical_url` | Canonical dichiarato dalla pagina, se valido |
| `provider` | Provider o adapter che ha fornito il documento |
| `query_id` | Ricerca/operazione che ha prodotto il recupero |
| `retrieved_at` | Timestamp UTC |
| `http_status` | Stato HTTP |
| `content_type` | Tipo MIME effettivo |
| `title` | Titolo normalizzato |
| `author` / `published_at` | Metadati, se disponibili e verificabili |
| `language` | Lingua stimata o dichiarata, con provenienza |
| `content` | Testo estratto |
| `content_hash` | Hash del contenuto normalizzato |
| `provenance[]` | Tutte le fonti/provider che hanno trovato la stessa pagina |
| `extractor` / `extractor_version` | Metodo e versione di estrazione |

L'ID deve essere stabile nel contesto di una ricerca e le fonti duplicate devono essere aggregate senza perdere la provenienza di ciascun provider.

## Collegamento alla risposta AI

Il contratto JSON 1.0 concordato usa `source_ids` in `direct_answer` e `key_points`. Il server deve verificare che ogni ID esista nel dossier prima di accettare l'output. Le citazioni non vanno risolte cercando URL nel testo libero: il modello riferisce ID e il backend li mappa a record verificati.

## Persistenza

Cache L1/L2 esistente non equivale a persistenza di dossier o audit trail. SQLite e JSONL sono state discusse come opzioni, non come dipendenze adottate. La scelta va presa soltanto dopo aver definito retention, dimensione, concorrenza, recovery, privacy e necessità di indicizzazione.

## Criteri di accettazione

- record validabile con schema versionato;
- URL e redirect conservati senza perdere la richiesta originale;
- deduplicazione con provenienza many-to-one;
- source ID sempre risolvibile;
- hash e timestamp riproducibili;
- nessuna affermazione fattuale senza almeno una fonte;
- test su duplicati, redirect, canonical errato, contenuto vuoto e ID sconosciuto.