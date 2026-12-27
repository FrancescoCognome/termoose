# Fonti dei modelli

**Stato:** CANONICO

Questo file separa le fonti dei checkpoint dai repository software elencati in external-projects.yaml. Gli URL derivano dalle conversazioni del progetto e non certificano che il checkpoint esatto sia quello attualmente installato.

## Regole

- Non dedurre il file GGUF dal nome del repository: verificare nome, quantizzazione, dimensione e hash.
- Distinguere checkpoint originale, conversione GGUF e mirror della community.
- Non confondere AILO-152M-Events-IT con AILO v2 Italian usato nell'esperimento PocketPal.
- La scelta TermSearch è Qwen 3.5 0.8B: non sostituirla con Qwen3-0.6B o altri checkpoint.
- Dove repository è null, la fonte esatta non è stata recuperata: non inventare un URL.
- Non committare i pesi.

Il catalogo strutturato è in [model-sources.yaml](../deps/model-sources.yaml).
