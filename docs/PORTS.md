# Registro delle porte locali

**Stato:** CANONICO

**Aggiornato:** 27 novembre 2026  
**Ambito:** Segretar IA su Android/Termux e servizi locali collegati.  
**Natura:** registro documentale ricostruito dalle baseline e dalle conversazioni disponibili; **non è un controllo live delle socket**.

## Come interpretare lo stato

- **[TESTATO - STORICO]**: la porta/endpoint ha risposto o il servizio è stato usato in un test documentato. Non implica che sia in ascolto adesso.
- **[DICHIARATO - DATA]**: assegnazione riportata in una baseline o memoria datata, senza nuova verifica.
- **[SPERIMENTALE]**: usata per prove, non considerata endpoint stabile.
- **[PROPOSTA]**: assegnazione suggerita in una conversazione, non ratificata né implementata.
- **[NON ASSEGNATA]**: nessuna porta attribuita nelle fonti consultate.
- **[LIBERA - DOCUMENTALE]**: nessuna assegnazione trovata per quella porta nelle fonti; la disponibilità effettiva va controllata sul dispositivo.

Una porta è considerata **assegnata** quando esiste una decisione o un uso documentato, non quando il processo è attualmente attivo. Tutti gli endpoint dei servizi Termux elencati sotto dovrebbero essere vincolati a `127.0.0.1`, salvo decisione esplicita e revisione di sicurezza.

## Registro principale

| Porta | Servizio / componente | Ruolo | Stato documentale | Note |
|---:|---|---|---|---|
| 5354 | Resolver DNS locale | Risoluzione DNS per il dispositivo | **[TESTATO - STORICO]** | Confermato operativo e condiviso con il traffico del telefono nella baseline TermSearch del 26/11. Non è un servizio LLM. |
| 8080 | Goose Router (`router.py`) | Gateway OpenAI-compatible; `/status`, `/route` | **[TESTATO - STORICO]** | Usato con Goose; il router avviava/fermava i backend on-demand. Ultimo stato operativo noto: test del 22/11; non verificato live. |
| 8081 | LLaMAntino-3-ANITA-8B | Report italiani / elaborazioni differite | **[TESTATO - STORICO]** | llama-server, CPU, Q4_K_M. |
| 8082 | DeepSeek-R1-Distill-Llama-8B | Ragionamento e debug differito | **[TESTATO - STORICO]** | llama-server, CPU, Q4_K_M. |
| 8083 | LiquidAI d1-omni-600M | Decision Engine / classificazione intenti | **[TESTATO - STORICO]** | Q8_0 + mmproj; usato anche in modalità shadow dal router. Non usarlo per decisioni binarie di rischio/autorizzazione. |
| 8084 | AILO-152M-Events-IT | Estrazione eventi in italiano | **[DICHIARATO - DATA]** | Endpoint riportato; la memoria non conserva quantizzazione e percorso GGUF esatti. |
| 8085 | — | — | **[LIBERA - DOCUMENTALE]** | Nessuna assegnazione trovata. Non risulta riservata. |
| 8086 | MiniCPM5-2B base | Worker agentico junior, tool calling, shell/text editor | **[TESTATO - STORICO]** | Q8_0, Adreno/OpenCL. Il contesto riportato varia tra snapshot (4096/8192/16384): verificare launcher/runtime. |
| 8087 | Proxy LFM2.5-8B-A1B | Endpoint compatibile OpenAI esposto al router/client | **[TESTATO - STORICO]** | Proxy Python con stop strings; il test completato ha restituito `finish_reason=stop`. |
| 8088 | Index-Translate-2B | Traduzione interattiva | **[PROPOSTA - STORICA]** | In una conversazione era indicata come passo successivo sulla 8088. Non risulta installata né avviata; assegnazione da ratificare prima dell'uso. |
| 8089 | — | — | **[LIBERA - DOCUMENTALE]** | Nessuna assegnazione trovata. |
| 8090 | gemma-cal E4B | Estrazione/pianificazione agenda e calendario | **[TESTATO - STORICO]** | Q4_K_M su CPU; test in italiano riuscito, circa 2–2,6 token/s. |
| 8091 | Liara-EuroLLM-1.7B | Router/chat leggero sperimentale | **[SPERIMENTALE]** | Q8_0; tool-call envelope corretto ma argomenti multi-campo inaffidabili. Non promuovere a router operativo senza nuovi test. |
| 8092 | LiquidAI d1-3B | Decisioni strutturate più accurate / fallback | **[SPERIMENTALE]** | Porta di prova. Q8_0 su GPU ha dato buoni risultati con prompt espliciti, ma l'uso RAM è elevato; Q4_K_M è risultato difettoso nei test riportati. |
| 8093 | Qwen3.5-0.8B (TermSearch) | Estrazione, confronto e sintesi delle evidenze | **[TESTATO - STORICO]** | llama-server su `127.0.0.1:8093/v1`, Q4_0, OpenCL, contesto 8192; test locale e `/health` OK il 25/11. Non confondere questo endpoint modello con un server HTTP completo dell'app TermSearch. |
| 8094–8096 | — | — | **[LIBERE - DOCUMENTALI]** | Nessuna assegnazione trovata nelle fonti consultate. |
| 8097 | LFM2.5-8B-A1B (upstream) | Backend llama-server dietro il proxy 8087 | **[TESTATO - STORICO]** | Endpoint interno del proxy; non è il punto d'accesso client raccomandato. |
| 8098 | Rizzo-PII Python microservice | Detector/pseudonimizzazione standalone prima dell'egress | **[TESTATO - STORICO]** | Chat del 23–25/11: servizio autenticato su `127.0.0.1:8098`; test E2E sintetico prepare/restore e token monouso superato. Non prova che sia installato o in ascolto ora; non risulta integrato nel router. |
| 8099 | — | — | **[LIBERA - DOCUMENTALE]** | Nessuna assegnazione trovata nelle fonti consultate. |

## Componenti previsti senza porta assegnata

Questi componenti compaiono nel catalogo o nelle decisioni, ma **non hanno un endpoint locale assegnato nelle fonti disponibili**. Non avviare né configurare un servizio su una porta scelta implicitamente.

| Componente | Ruolo previsto | Stato | Porta |
|---|---|---|---|
| Rizzo-PII | Anonimizzazione prima dell'invio a provider remoti | Servizio standalone testato storicamente; integrazione router non implementata | **8098 (storica)** |
| Embedding Gemma 2 | Embedding per memoria/RAG | Pianificato | **Non assegnata** |
| LensVLM | Visione e memoria multimodale | Pianificato | **Non assegnata** |
| Limite-1B-Violetto | Matematica | Pianificato | **Non assegnata** |
| Index-Translate-2B | Traduzione interattiva | Pianificato; vecchia proposta 8088 non ratificata | **Non assegnata (proposta storica: 8088)** |
| Index-Translate-9B | Traduzione differita/offline | Pianificato | **Non assegnata** |
| Ornith-1.5-9B | Supervisione | Proposta | **Non assegnata** |
| Timestral-209M | Forecasting | Proposta | **Non assegnata** |
| Bonsai-2-9B / 27B | Agente/supervisore | Proposta | **Non assegnata** |
| AILO-152M-v2-ITA | Preparazione query italiane e supporto Quick per TermSearch | Pianificato, non installato alla baseline 25/11 | **Non assegnata** |
| Obsessive-1.7B | Ricerca fattuale in inglese per TermSearch | Pianificato, non installato alla baseline 25/11 | **Non assegnata** |
| SearXNG locale | Provider di ricerca per TermSearch | Guida di installazione individuata; non installato/testato | **Non assegnata** |
| Notex HTTP API | Notebook documentali locale | Selezionato; deployment non implementato | **Non assegnata** |
| Freebuff / freebuff-gateway | Estensione dell'ecosistema agentico | Interesse/proposta discussa; nessuna integrazione runtime confermata in questa baseline | **Non assegnata** |
| Server HTTP dell'app TermSearch | API web dell'applicazione Node/Express | Applicazione esterna con checkout separato; nessuna porta locale confermata nel registro Segretar IA | **Non assegnata in questo registro** |

Nota Notex: bind previsto `127.0.0.1`; assegnare una porta soltanto dopo controllo live delle socket e prova Termux.

Brave Search e Tavily sono provider API remoti pianificati, non server locali: non richiedono una porta locale dedicata. L'eventuale porta di un'istanza SearXNG o del server web TermSearch andrà registrata solo dopo aver scelto la configurazione e verificato il bind effettivo.

## Regole di assegnazione

1. **Nessuna collisione:** prima di assegnare una porta, controllare socket in ascolto e configurazioni di tutti i servizi.
2. **Loopback per default:** usare `127.0.0.1`; non esporre su `0.0.0.0` senza una decisione esplicita.
3. **Front door e upstream distinti:** documentare entrambi i lati dei proxy. Esempio: client/router → 8087 → llama-server 8097.
4. **Endpoint stabili per i ruoli condivisi:** usare porte dedicate per gateway/router e servizi persistenti; per modelli pesanti avviati uno alla volta è possibile riutilizzare un endpoint solo se il router gestisce esplicitamente il ciclo di vita e il contratto resta compatibile.
5. **Non prenotare per supposizione:** una porta citata come esempio o proposta in una vecchia conversazione non diventa automaticamente assegnazione. Le proposte devono avere stato e motivazione.
6. **Aggiornamento contestuale:** ogni nuova assegnazione o cambio porta aggiorna questo registro, `docs/INFRASTRUCTURE.md` e, per i modelli llama.cpp, `config/models.yaml`.
7. **Verifica runtime:** registrare data, comando di verifica, PID/processo, bind address, endpoint health e risultato funzionale. La sola risposta di `/health` non dimostra che il modello abbia completato correttamente un task.
8. **Rilascio:** quando un servizio viene dismesso, non cancellare la storia; marcare la porta come liberata con data e motivo.

## Procedura minima per un inventario live

Da eseguire in Termux prima di avviare o spostare servizi (non eseguita durante la stesura di questo documento):

```bash
printf '%s\n' '=== TCP listening ==='
ss -ltnp
printf '%s\n' '=== UDP listening ==='
ss -lunp
printf '%s\n' '=== Known Segretar IA ports ==='
ss -ltnp 2>/dev/null | grep -E ':(5354|808[0-9]|809[0-9])\b' || true
```

Dopo l'inventario, confrontare ogni listener con il registro e aggiornare lo stato senza dedurre che un endpoint sia funzionale dalla sola presenza della socket.

## Fonti e limiti

- `docs/INFRASTRUCTURE.md` e `config/models.yaml`: assegnazioni storiche dei server Goose/modelli.
- `docs/WEB_SEARCH.md` e `docs/TERMUX_BASELINE.md`: endpoint Qwen TermSearch 8093, resolver 5354 e componenti TermSearch non ancora integrati.
- Memorie e conversazioni del progetto fino al 27 novembre 2026: test del router/agenda del 22 novembre e proposta storica Index-Translate-2B su 8088; servizio Rizzo-PII standalone testato su 8098 nelle chat 23–25/11.
- Le assegnazioni non provano lo stato corrente del telefono; le porte indicate come libere sono libere **solo secondo le fonti documentali**, non secondo un controllo live.
