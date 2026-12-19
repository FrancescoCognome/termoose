# HarnessMM — adapter Mercury

**Stato:** [PROPOSTA] — analisi del punto d'integrazione; nessuna modifica a Mercury e nessun adapter implementato.  
**Ambito:** valutazione di un'integrazione HarnessMM nel loop agentico Mercury.

## 1. Contesto host

Mercury è un agente personale autonomo e complementare a Goose. La documentazione di Termoose descrive il suo uso di TypeScript/Node.js e Vercel AI SDK, con streamText/generateText, discovery dinamica dei tool e ciclo multi-step.

HarnessMM upstream non fornisce un adapter Mercury già pronto. La maggiore vicinanza allo stack JavaScript può rendere Mercury un candidato iniziale per un prototipo, ma non dimostra compatibilità.

## 2. Punto d'integrazione necessario

Il punto utile è il confine tra uno step completato e la successiva richiesta al modello, prima che l'host invii quella richiesta. In quel punto l'adapter può:
- costruire l'Execution Context;
- ottenere il catalogo tool e la policy correnti;
- chiedere a HarnessMM se esiste un percorso EDG eleggibile;
- sottoporre una callback tipizzata al dispatcher Mercury;
- correlare la receipt con lo step e la richiesta che sarebbe stata inviata al modello;
- restituire il controllo al normale ciclo Mercury.

onStepFinish di Vercel AI SDK viene eseguito dopo lo step: da solo non dimostra di poter sostituire la chiamata al modello successiva. Potrebbe essere necessario rendere esplicito il ciclo multi-step nel codice host, preservando streaming, tool discovery e gestione degli errori.

## 3. Vincoli

- il dispatcher e le permission/capability Mercury restano autoritativi;
- HarnessMM non invoca direttamente i tool e non bypassa Ask Me o le conferme;
- Allow All e approvazioni persistenti generalizzate non vengono abilitate;
- la discovery dinamica non rende automaticamente riutilizzabile un tool: ID e schema devono essere stabilizzati e verificati per la sessione;
- nessuna condivisione implicita con il Second Brain personale di Mercury;
- nessun task GitHub o comando TAB viene inoltrato a Mercury;
- EDG, receipt, configurazioni e audit restano separati da Goose.

## 4. Sequenza di verifica

1. Identificare release e commit Mercury effettivamente scelti; verificare l'API Vercel AI SDK della versione installata.
2. Documentare il loop multi-step corrente e il punto pre-modello.
3. Creare un dispatcher mock e tool sintetici, senza accesso al filesystem reale.
4. Verificare GDR e CCS su una sequenza deterministica, inclusi mismatch e fallback.
5. Collegare un dispatcher Mercury non privilegiato solo dopo la review dei contratti.
6. Misurare qualità, costi, latenza e comportamento in errore.

Mercury è il candidato raccomandato per il primo prototipo host soltanto dopo la stabilizzazione dei contratti SB/KB e dell'Execution Receipt. Nessuna installazione o integrazione è autorizzata o dichiarata completata.
