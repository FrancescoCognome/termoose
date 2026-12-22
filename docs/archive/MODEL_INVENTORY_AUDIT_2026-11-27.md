# Audit del catalogo modelli e delle prove — 27 novembre 2026

## Esito

Il catalogo dei modelli è utile ma **non è ancora un inventario runtime completo**. Le fonti permettono di ricostruire ruoli, endpoint storici, quantizzazioni e alcune prove, ma restano differenze tra memoria del 22 novembre, configurazioni/launcher catturati il 26 novembre e test precedenti. Questo documento registra i dati supportati senza trasformare un endpoint storico in un processo attualmente attivo.

## Criteri

- **TEST CONFERMATO:** output osservato dall'utente nella chat.
- **CAPTURA SORGENTE:** argomenti o percorsi letti da un launcher nel bundle del 26-11; non prova che il processo fosse attivo.
- **STATO RIFERITO:** presente in memoria o documentazione a una data.
- **DA VERIFICARE:** path, hash, CLI o backend non dimostrati.
- **SCARTATO/ROTTO:** test negativo che impedisce di raccomandare quel checkpoint/configurazione.

Fonti: Kai + Goose - Parte 1.md, Kai + Goose - Parte 2.md, Memoria Claude.txt, bundle launcher del 26-11, docs/MODELS.md e config/models.yaml. Gli export completi restano fuori dal repository.

## Registro per modello

| Modello | Ruolo/stato ricostruito | Prove e fonti | Gap |
|---|---|---|---|
| Groq gpt-oss-120B | Coordinatore cloud Goose; testato | Workflow con tool e delega riusciti; Memoria Claude L60-L68 | TPM/ZDR sono storici e dipendono da account/policy; verificare provider attuale |
| LLaMAntino-3-ANITA-8B Q4_K_M | Report italiani differiti; endpoint storico 8081; launcher presente nel bundle 26-11 | Scelta dopo che Italia 9B Instruct non era disponibile in GGUF affidabile; Parte 1:L15118-L15520; Memoria Claude L23-L26 | Hash GGUF e prompt/template effettivi non registrati nel manifest |
| DeepSeek-R1-Distill-Llama-8B Q4_K_M | Reasoning/debug differito; endpoint storico 8082 | Memoria Claude L23-L26 e catalogo modelli | Non compare tra i launcher dedicati catturati il 26-11; stato successivo da verificare |
| d1-omni-600M Q8_0 + mmproj | Classificatore/router 8083, avviato dal router storico | Parte 2:L1355-L1358; benchmark distinti e shadow mode in Memoria Claude L62-L68 | Risultati diversi tra test e prompt; non usare per consenso, rischio o autorizzazione |
| AILO-152M-Events-IT Q4_K_M | Estrattore italiano; endpoint storico 8084; test JSON riuscito | Parte 1:L17759-L17767: finish_reason stop, 57 token, JSON con titolo/data/ora/luogo/partecipanti | Il campo data restituito era relativo (“domani”); il test non dimostra normalizzazione calendario o gestione multi-evento |
| MiniCPM5-2B base Q8_0 | Worker agentico locale; endpoint 8086; GPU/OpenCL; delega Goose riuscita | Memoria Claude L23-L26 e L60-L68; launcher capture 26-11; riduzione contesto a 8192 in Parte 2:L7465-L7479 | Configurazioni storiche indicano 4096, 8192 e 16384; la cattura 26-11 è il riferimento più recente per il launcher (8192) |
| LFM2.5-8B-A1B Q4_K_M | Chat/supervisione tramite proxy 8087 → upstream 8097 | Parte 2:L132-L157: test proxy riuscito, finish_reason stop, 242 token, 90 secondi; launcher capture 26-11 | Path GGUF e stop strings da registrare; latenza alta per interazione |
| gemma-cal E4B Q4_K_M | Specialista agenda multi-turno, endpoint storico 8090 | Parte 2:L350-L507: test italiano con due eventi; launcher capture 26-11 | Il launcher catturato usa -ngl 99 ma LD_LIBRARY_PATH vuoto: GPU offload non dimostrato e probabilmente non attivo |
| Liara-EuroLLM-1.7B Q8_0 | Esperimento router/chat, endpoint storico 8091 | Parte 2:L554-L846: selezione tool semplice corretta, parametri multi-campo persi/troncati | Non usarlo per scritture strutturate senza nuovo protocollo e test; nessun launcher dedicato nel bundle 26-11 |
| d1-3B Q8_0 | Supporto decisionale più accurato; endpoint di test 8092; CPU e GPU/OpenCL provati | CPU: Parte 2:L1165-L1267 (15,1 s primo test; 2,5–5,1 s a caldo). GPU: Parte 2:L7334-L7377 (0,5–0,7 s; 17/18 rischio2, 15/15 requires_action2) | Consumo con MiniCPM: circa 1,0 GB RAM libera; non realistico mantenerli residenti insieme con margine sicuro |
| d1-3B Q4_K_M | Variante GPU da non usare | Parte 2:L7601-L7688: 1/12 intent2, 9/18 rischio2, 8/15 requires_action2; numerose risposte “no” con confidenza elevata | Fallimento semantico silenzioso, non semplice perdita marginale di accuratezza |
| Spark-X2.6-4B | Senior coding candidato/esperimento fork | Memoria Claude L25; Parte 1:L17920-L19616 | Fork locale riportato ma nessun launcher finale; non classificare come worker attivo |
| Rizzo-PII 0.3B | Detector PII previsto come microservizio Python, opzione A scelta dall'utente | Parte 1:L17542-L17600; L17665-L17667; L17759-L17761 | Non installato/integrato; audit dedicato in PII_PIPELINE_AUDIT_2026-11-27.md |
| Qwen3.5-0.8B Q4_0 | Sintesi/evidence extraction TermSearch, server storico 8093 | Documentazione TermSearch e config/models.yaml: test locale 25-11, context 8192, GPU 99, reasoning budget 1536 | Repo esatto del checkpoint non registrato; schema JSON non validato end-to-end |
| AILO-152M-v2-ITA | Query formulation TermSearch | deps/model-sources.yaml | Pianificato/non installato al 25-11; distinto da AILO-152M-Events-IT |
| Obsessive-1.7B | Ricerca fattuale inglese TermSearch | deps/model-sources.yaml | Pianificato/non installato al 25-11 |
| Embedding Gemma 2, LensVLM, Limite-1B-Violetto, Index-Translate-2B/9B, Ornith-1.5-9B, Timestral-209M | Modelli candidati | MODELS.md, config/models.yaml e Memoria Claude L25-L26 | Nessuna prova d'installazione nei materiali consultati |

## Riconciliazioni tecniche da applicare al catalogo

### MiniCPM5-2B

La cronologia registra più contesti: 16384 in una memoria iniziale, 4096 nello snapshot config precedente e 8192 dopo la prova di convivenza RAM. Il launcher catturato il 26-11 usa 8192. Il catalogo deve quindi indicare 8192 come valore del launcher catturato, conservando 4096/16384 come valori storici superati o discordanti, non come configurazione corrente.

### gemma-cal E4B

Il test funzionale italiano è riuscito. Tuttavia, il launcher di riferimento catturato il 26-11 richiede 99 layer con -ngl 99 ma imposta LD_LIBRARY_PATH vuoto. Nel progetto LD_LIBRARY_PATH vuoto è usato per la modalità CPU, mentre /vendor/lib64 è necessario per OpenCL Adreno. La configurazione non prova quindi l'offload GPU: non descriverla come GPU-accelerated finché il log llama.cpp non mostra esplicitamente backend/layer effettivi.

### d1-3B

Non esiste un singolo esito “Q8 buono / Q4 cattivo” senza specificare backend e test:
- Q8_0 CPU: lento ma funzionante, 2,5–5,1 secondi a caldo nel test di formulazione.
- Q8_0 GPU/OpenCL: circa 0,5–0,7 secondi; buoni risultati su rischio2 e requires_action2.
- Q4_K_M GPU: output sistematicamente errato e troppo sicuro; da considerare non utilizzabile.

La memoria disponibile con MiniCPM e Q8_0 scendeva a circa 1,0 GB; il 3B va considerato on-demand, non residente accanto al worker coding.

### AILO-152M-Events-IT

Il test conferma un JSON sintatticamente valido e i campi principali. Il valore data era “domani”, non una data ISO normalizzata. La pipeline agenda deve quindi normalizzare date relative separatamente e non considerare il test un round-trip completo con calendario.

## Correzioni documentali in questo aggiornamento

1. Portare MiniCPM a 8192 come configurazione del launcher catturato il 26-11, mantenendo la cronologia dei valori precedenti.
2. Correggere lo stato AILO da semplice endpoint riferito a test JSON confermato, aggiungendo path, quantizzazione Q4_K_M e contesto nativo 512.
3. Registrare d1-3B Q8_0 come testato sia CPU sia GPU/OpenCL; mantenere Q4_K_M GPU come fallimento.
4. Registrare per gemma-cal la discrepanza -ngl 99 / LD_LIBRARY_PATH vuoto e rimuovere qualsiasi affermazione non provata di offload GPU.
5. Aggiungere i dettagli del proxy LFM2.5 e la latenza osservata.
6. Conservare tutti i modelli pianificati come tali; non convertirli in installati solo perché citati nelle prime liste.

## Limiti dell'audit

- Nessun modello è stato caricato o interrogato in questo aggiornamento.
- Nessun hash dei pesi GGUF è stato raccolto.
- La cattura launcher del 26-11 è statica e non fornisce PID o stato processi.
- La presenza di un modello in una memoria storica non prova che il file esista ancora.
- Le prestazioni dipendono da quantizzazione, build llama.cpp, backend, contesto, KV cache, RAM libera e temperatura del dispositivo.

## Esito

Il catalogo è **parzialmente coerente** e ora dispone di una matrice probatoria più precisa. I principali conflitti documentali risolvibili sono MiniCPM context 8192, AILO test e configurazione Gemma non dimostrata GPU. Restano aperti hash/path dei pesi, stato live, modello sorgente Qwen3.5, verifica del runtime Goose e acquisizione di benchmark ripetibili. Questo inventario tecnico dei modelli/runtime resta incompleto; ciò non contraddice la convergenza documentale della knowledge base, che riguarda il corpus delle fonti e la sintesi delle evidenze, non la presenza live dei modelli.
