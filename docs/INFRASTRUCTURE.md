# Infrastruttura Termux

## Ambiente riportato

- Dispositivo: OnePlus Nord 4 CPH2663.
- SoC: Snapdragon 7+ Gen 3; GPU Adreno con OpenCL tramite build llama.cpp.
- RAM: 16 GB; Android 16 secondo memoria del 19 novembre 2026.
- Termux come ambiente nativo per inferenza/esecuzione.
- Percorso Kai/Alpine discusso separatamente; non assumere un collegamento operativo a Termoose.

## Directory storiche

- `~/kai-ecosystem/` workspace principale;
- `~/kai-ecosystem/scripts/`, `logs/`, `backups/mindwtr/`;
- `~/llama.cpp/` build principale;
- `~/llama.cpp-spark/` fork sperimentale;
- `~/goose-xdg/goose/` configurazione Goose separata.

Verificare esistenza e contenuto prima di riutilizzare o sovrascrivere.

## Porte storiche

| Porta | Servizio riportato |
|---|---|
| 8080 | Router Python, endpoint OpenAI compatibile, `/status`, `/route` |
| 8081 | LLaMAntino |
| 8082 | DeepSeek |
| 8083 | d1-omni-600M |
| 8084 | AILO |
| 8086 | MiniCPM |
| 8087 | Proxy LFM2.5 (upstream storico 8097) |
| 8090 | gemma-cal |
| 8091 | Liara |
| 8092 | d1-3B di prova |

È una mappa storica, non inventario corrente. Prima di avviare servizi controllare processi, porte e script.

## Goose e router

- Versione riportata: Goose 1.6.0.
- Config standard: `~/.config/goose`.
- Config router: `XDG_CONFIG_HOME=~/goose-xdg/goose`.
- Provider router: `kai_router`, endpoint storico `http://127.0.0.1:8080/v1/chat/completions`.
- Variabile chiave: `KAI_ROUTER_KEY`.
- `/tmp` non risultava scrivibile nella configurazione descritta.

## Vincoli e lezioni operative

- Android può terminare processi in background.
- `termux-wake-lock` è stato usato per mantenere attivo il processo; `termux-wake-unlock` lo rimuove.
- Gli script server possono restare in background: evitare pipe che attendono il processo principale; redirigere output su file.
- ADB può mostrare temporaneamente device offline.
- Blocchi shell molto lunghi possono essere spezzati dall'incolla: preferire script su file.
- Prima di patch al router, fare backup e validare sintassi.
- Un modello pesante alla volta è il vincolo storico; misurare RAM prima di cambiare.

## Inventario iniziale

1. Versione Termux/Android e kernel.
2. `command -v goose`, `goose --version`.
3. Processi router/llama-server/Goose.
4. Porte in ascolto e stato router.
5. RAM, spazio disco e wake lock.
6. Script e modelli realmente presenti.
7. Log recenti senza esporre chiavi o segreti.