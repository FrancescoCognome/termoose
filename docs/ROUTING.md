# Routing e Decision Engine

**Baseline:** ricostruzione delle prove fino al 22 novembre 2026; non è una verifica runtime.

## Revisione dello snapshot

La revisione statica di router-v4.py è in [ROUTER_REVIEW.md](ROUTER_REVIEW.md). Lo snapshot non include le patch successive documentate in [ROUTER_PATCH_HISTORY.md](ROUTER_PATCH_HISTORY.md) e non va promosso come versione finale.

## Obiettivo

Il router gestisce modello, strategia, preset, strumenti, retry, escalation, supervisione e stop. Non si limita alla categoria della richiesta.

## Architettura runtime storica

- Router Python in Termux, porta 8080, bind 127.0.0.1.
- API compatibile OpenAI: /v1/chat/completions; endpoint diagnostici /status e /route.
- Backend storici: d1-omni-600M (8083), MiniCPM5-2B (8086), LFM2.5 proxy (8087, upstream 8097), gemma-cal (8090).
- Goose usa un profilo provider separato con XDG_CONFIG_HOME e base URL locale del router.
- Avvio storico tramite router-start.sh; modalità cloud richiesta per default, con KAI_CLOUD=0 prevista per il percorso offline.

Porte e percorsi sono storici e vanno verificati prima dell'uso.

## Instradamento cloud e subagenti

- La richiesta principale che contiene subagent__execute_task viene inoltrata a Groq con GPT-OSS-120B.
- Il coordinatore riceve solo gli strumenti necessari: dynamic_task__create_task e subagent__execute_task.
- Il prompt del coordinatore include data/ora correnti, comando agenda, obbligo di rileggere/verificare le scritture, divieto di inventare ID e istruzione di lavorare un compito alla volta.
- execution_mode sequential è stato testato; il router locale serializza il lavoro perché c'è un solo worker agentico.
- I subagenti vengono inoltrati a MiniCPM con developer__shell e developer__text_editor, salvo la dieta condizionata descritta sotto.
- Titoli/attività di servizio possono essere inviati al backend locale con thinking disabilitato e budget ridotto.

## Budget Groq

La versione storica del router ha sostituito il limitatore prudenziale con la lettura delle intestazioni di rate limit restituite dal provider.

- Limite osservato nella configurazione di allora: 8.000 token/minuto.
- Replenishment stimato dai dati osservati: circa 8.000/60 token al secondo.
- Il router aggiorna il saldo dai token residui comunicati dal provider.
- In caso di HTTP 429 azzera il saldo e ritenta secondo il tempo di attesa indicato.
- Il budget massimo di output del coordinatore era stato portato da 800 a 2.000 token.
- La stima del limitatore conteggiava al massimo 600 token di output per evitare attese eccessive.

Il limite e il formato delle intestazioni sono specifici del provider/account e devono essere riverificati.

## Decision Engine d1

### d1-omni-600M

- Endpoint storico 127.0.0.1:8083.
- Criteri di classificazione intent2.
- Soglia storica 0,35 per il percorso di richieste senza strumenti; incertezza o bassa confidenza ricadevano sul percorso chat.
- Modalità shadow: decisioni annotate in logs/decisions.jsonl senza cambiare il routing principale.
- Il log shadow raccoglie testo, intento, confidenza e latenza per richieste principali e subagenti.

I benchmark hanno mostrato buona accuratezza su intenti semplici ma risultati insufficienti per rischio, conferma, necessità di azione e complessità. d1 non autorizza comandi e non sostituisce le policy deterministiche.

### Dieta condizionata dei tool

Una patch successiva ha introdotto un classificatore per i subtask agentici, con cache in memoria:

- se l'intento è agenda o matematica e la confidenza è almeno 0,7, il router mantiene soltanto developer__shell;
- negli altri casi mantiene il set di strumenti completo;
- la classificazione fallita o incerta non restringe i tool;
- la cache è limitata e viene svuotata oltre una dimensione prefissata.

La prova storica ha ridotto il prompt degli intenti agenda/matematica a circa 2.4–3.0k caratteri; i task coding a bassa confidenza mantenevano entrambi gli strumenti. Questa dieta riduce superficie e token, ma non è una policy di sicurezza.

## Gestione output

- Per conteggi, il coordinatore deve chiedere il solo numero e usare strumenti deterministici come wc -l.
- Per elenchi lunghi, l'esecutore riporta le prime 40 righe e il totale.
- Il coordinatore deve dichiarare il troncamento intenzionale e verificare il totale.
- Le richieste parallele vengono trasformate in esecuzione sequenziale quando c'è un solo worker.

## Guardie di sicurezza — limite noto

La guardia storica intercettava alcune famiglie di comandi distruttivi nelle risposte locali non in streaming: rimozioni ricorsive/forzate, formattazione filesystem, dd, scritture su device, chmod ricorsivo pericoloso, fork bomb, shutdown e reboot.

La cronologia descrive una conferma utente entro 10 minuti dal blocco che autorizzava un solo comando per 120 secondi. La variabile KAI_ALLOW_DANGER=1 disattivava la guardia.

**Limiti:** non copriva lo streaming, non era una sandbox e non copriva tutte le varianti sintattiche. Non va considerata sufficiente per autonomia non supervisionata. La copertura streaming e i test di regressione erano ancora pendenti.

## Ruolo d1-3B

Un test su d1-3B Q8_0 ha dato risultati migliori su domande esplicite di rischio/azione, ma consumava circa 2,2 GB RAM e non era realistico mantenerlo insieme a MiniCPM nelle condizioni misurate. Il Q4_K_M era riportato difettoso. Non promuovere nessuna variante senza nuovi test.

## Gerarchia operativa

1. Controlli deterministici e autorizzazioni.
2. d1-600M per intenti già validati.
3. Modello cloud coordinatore per richieste con strumenti, se abilitato.
4. MiniCPM come worker locale; senior/alternative solo se configurati.
5. Verifica deterministica degli effetti.
6. Retry, escalation o stop.

## Metriche

Registrare token, modello, preset, lingua, confidenza, scelta, latenza, tempo caricamento, RAM picco, chiamate, retry, esito verificato, escalation e costo per task riuscito.

Non confondere decisions.json usato dai benchmark con logs/decisions.jsonl usato dalla modalità shadow.

## Stato

**[CONFERMATO - TEST]** Goose/Groq/MiniCPM hanno completato task agentici, uso agenda e verifiche; sequenzializzazione, dieta e conteggio 92 file sono stati osservati.  
**[DA RICOSTRUIRE]** file router finale completo a partire da v4 e patch successive.  
**[DA VERIFICARE]** versione Goose, provider, rate limit, script, processi, porte, guardia e stato attuale dei backend.
