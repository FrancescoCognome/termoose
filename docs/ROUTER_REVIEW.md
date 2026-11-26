# Revisione statica di router-v4.py

**Oggetto:** archive/recovered-2026-11-22/router-v4.py  
**Hash registrato nello snapshot:** e884b4aa52370662c1743da72f47b5d2cf91ad99  
**Metodo:** lettura statica; nessuna esecuzione e nessun audit live.  
**Ambito:** solo lo snapshot v4. Le patch successive descritte in ROUTER_PATCH_HISTORY.md possono correggere o modificare alcuni punti.

## Cosa contiene v4

- HTTP server compatibile OpenAI su 127.0.0.1:8080.
- d1-omni-600M avviato on-demand su 8083 e classificazione con soglia 0,35.
- Routing tra agenda/Gemma-Cal, coding/MiniCPM e chat/LFM2.5.
- Gestione sticky per task agentici.
- Dieta strumenti coding e cloud.
- Inoltro delle richieste principali agentiche a Groq/GPT-OSS-120B.
- Avvio/arresto dei backend per mantenere un modello pesante alla volta.
- Relay streaming e log di contenuto, reasoning e tool calls.

## Rischi e limiti dello snapshot

### Critici / alti

1. **Nessun limite Content-Length.** do_POST legge l'intero body senza cap; un client locale può inviare payload molto grandi.
2. **Nessuna autenticazione.** Il bind su 127.0.0.1 riduce l'esposizione di rete, ma non impedisce a un'altra app/processo locale di chiamare il router.
3. **Shell e process management.** ensure_d1 usa Popen(..., shell=True); stop_all_except usa pkill -9 -f su pattern di command line. I comandi sono in gran parte costanti, ma i pattern possono colpire processi non gestiti dal router.
4. **Validazione input incompleta.** do_POST presume che il body sia un oggetto e che messages/tools abbiano la struttura prevista. classify presume la presenza di answers.intent.choice e probabilities[choice]; risposta d1 malformata può causare 500.
5. **Rate limit approssimativo.** TPM_BUDGET=7000 e stima len(JSON)/3.3+300 sono in memoria, non persistenti e non basati sull'uso effettivo comunicato dal provider. Le patch successive hanno introdotto una gestione più evoluta, da ricostruire nel file finale.
6. **Relay HTTP incompleto.** relay inoltra Content-Type e X-Route, ma non replica in modo completo status/header del backend. Non gestisce esplicitamente la disconnessione del client.
7. **Guardia sicurezza assente in v4.** La protezione per pattern distruttivi è stata aggiunta dopo nello storico e non va attribuita a questo snapshot. La versione successiva risultava comunque non coprire lo streaming.

### Medi / operativi

8. **pkill forzato.** L'uso di SIGKILL impedisce shutdown pulito e può interrompere richieste in corso.
9. **Lock globale backend.** backend_lock serializza l'intera richiesta locale, compreso il tempo di generazione: limita la concorrenza ma evita l'avvio simultaneo di modelli pesanti.
10. **Sticky routing di 300 secondi.** Un task agentico può influenzare richieste successive anche se il loro intento è cambiato.
11. **D1 non è sempre disponibile.** È avviato on-demand; /status può mostrare d1=false fino alla prima classificazione.
12. **Prompt agenda minimale.** wrap_agenda dichiara che il calendario esistente non è fornito e rimuove tools/tool_choice; dipende da un ActionPlan esterno e da prompt/schema non inclusi nel router.
13. **Log potenzialmente sensibili.** Il relay registra porzioni di testo e tool calls. I log devono avere retention e permessi restrittivi.
14. **Cloud state fissato all'avvio.** GROQ_KEY e CLOUD_ON sono calcolati al momento dell'import; modifiche successive all'ambiente non aggiornano lo stato.
15. **Parser chiave Groq fragile.** Il fallback legge secrets.yaml con regex, non con un parser YAML; chiavi con spazi o formati complessi possono non essere lette.

## Correzioni introdotte dopo v4 da verificare nel file finale

La cronologia successiva riporta:
- tool aggiuntivo dynamic_task__create_task nel set cloud;
- rate limiting aggiornato con intestazioni Groq e replenishment;
- guardia comandi distruttivi con conferma temporanea;
- prompt cloud con data/ora e verifiche;
- d1 shadow logging e criteri intent2;
- dieta condizionata dei tool per agenda/matematica;
- serializzazione esplicita e output limitato per elenchi lunghi;
- max_tokens coordinatore aumentato a 2000.

Queste modifiche non sono presenti nello snapshot v4 e non devono essere applicate per supposizione: recuperare i blocchi di patch e controllare ogni precondizione.

## Decisione

Mantenere router-v4.py come snapshot storico non eseguibile per default. La ricostruzione finale deve partire da v4 in una copia, applicare le patch in ordine, eseguire controlli statici e test con fixture, quindi essere archiviata come router ricostruito. Nessuna sostituzione del router live senza successivo confronto con Termux.
