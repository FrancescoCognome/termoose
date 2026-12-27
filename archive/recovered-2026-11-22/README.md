# Codice recuperato dalle conversazioni

Questa directory conserva snapshot di codice estratti dalle conversazioni del progetto, con provenienza e data. **Non è il runtime ufficiale attuale e non va eseguito direttamente.**

## Contenuto

| File | Origine / significato | Avvertenze |
|---|---|---|
| `router-v4.py` | Router v4 completo, conversazione Parte 2, 22-11-2026 | Snapshot prima di ulteriori patch successive; verificare sicurezza, routing, provider, API e compatibilità |
| `router-last-tested.py.gz` | Ricostruzione dell'ultima revisione router testata il 22-11-2026, applicando in ordine le patch documentate | Sorgente compresso; hash e procedura di estrazione in `router-last-tested.sha256` e `docs/ROUTER_RECONSTRUCTION.md`; non è runtime certificato |
| `agenda-v2.py` | Adapter calendario Android + Mindwtr, Parte 2 | Contiene operazioni di scrittura; controllare schema, remote rclone, backup e permessi prima di usarlo |
| `start-deepseek.sh` | Launcher DeepSeek con reasoning budget 0 | Verificare modello, flag llama.cpp e percorso |
| `start-deepseek-earlier.sh` | Launcher DeepSeek precedente | Conservato per tracciare l'evoluzione; non preferire al successivo |
| `start-minicpm.sh` | Launcher MiniCPM5-2B | Il context size in altre fonti è discordante |
| `start-gemma-cal.sh` | Launcher gemma-cal | Percorsi e parametri da verificare |
| `start-llamantino.sh` | Launcher LLaMAntino | Il contesto è stato poi portato a 8192 |
| `llama31-template.jinja` | Template Llama 3.1 riportato come usato per LLaMAntino/DeepSeek | Confrontare con il template attualmente installato |
| `router-start.sh` | Avvio router | Dipende da percorsi e variabili storiche |
| `kai.sh` | Wrapper comando kai | Il nome Kai è storico; non implica implementazione Kai in Termoose |
| `goose-hybrid.sh` | Wrapper Goose hybrid | Dipende dalla configurazione Goose locale |
| `d1-bench.py` | Benchmark d1 | Dataset e scoring sono quelli della conversazione, non un benchmark generale |
| `router-start.sh`, `kai.sh`, `goose-hybrid.sh` | Wrapper e avvio router/Goose | Nomi e profili Kai sono storici; non implicano che Kai faccia parte del runtime Termoose |

## Regole di promozione

Prima di spostare un file da questa directory a `scripts/` o `config/`:

1. confrontarlo con la versione live su Termux;
2. ricostruire tutte le patch successive presenti nella conversazione;
3. rimuovere riferimenti impropri a Kai e normalizzare i percorsi Termoose;
4. verificare che non contenga segreti o dati personali;
5. eseguire lint/syntax check e test isolati;
6. controllare le operazioni distruttive e le scritture remote;
7. documentare rollback e data del test.

Gli snapshot sono utili per recuperare logica e lavoro già svolto, non sono una certificazione di sicurezza o di stato corrente.


Il sorgente router ricostruito si estrae con `gzip -dc router-last-tested.py.gz > /tmp/router-last-tested.py`. La ricostruzione ha superato compile check e fixture locali; non è stata eseguita sul dispositivo. Vedere `docs/ROUTER_RECONSTRUCTION.md` per metodo, hash, risultati e limiti.
