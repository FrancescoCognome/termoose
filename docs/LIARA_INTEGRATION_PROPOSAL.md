# Proposte di integrazione ispirate a Liara

**Stato:** [PROPOSTA] — non implementato, non approvato come impegno di rilascio  
**Data:** 26 novembre 2026  
**Riferimento:** [Liara Toolkit](https://github.com/adoslabsproject-gif/Liara-toolkit) e [Liara-EuroLLM-1.7B](https://huggingface.co/adoslabs/liara-eurollm-1.7b)

Questo documento formalizza le capacità di Liara che possono essere adattate a Termoose. L'obiettivo è riutilizzare i contratti e i comportamenti compatibili con Liara-EuroLLM-1.7B, non importare l'applicazione Rust/Tauri né vendorizzare il toolkit.

## Analisi dei difetti già osservati

Le prove reali con Liara-EuroLLM-1.7B hanno mostrato selezione corretta degli strumenti ma perdita/alterazione di argomenti multi-campo. La diagnosi storica è in [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md); il design teorico, basato sulla revisione upstream fissata e da completare prima di qualsiasi nuovo test su Termux, è in [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md). Il lavoro è tracciato nell'[issue #13](https://github.com/FrancescoCognome/termoose/issues/13). Il punto bloccante è ricostruire il contratto realmente usato per il fine-tuning, non continuare a provare schemi di tool inventati.

## Decisioni di perimetro

- **Compatibilità modello:** Liara-EuroLLM-1.7B è stato addestrato specificamente sul protocollo di tool calling Liara. Termoose deve preservarne il contratto: ChatML, blocco `# Tools` in formato Hermes-style, `<tool_call>{"name":"…","arguments":{…}}</tool_call>` e risposta `<tool_response>`.
- **Runtime proprietario:** implementare in Node.js gli adapter e il runtime Termoose. Il catalogo degli strumenti deve essere una fonte unica da cui derivare prompt, validazione degli argomenti e, dove supportato, grammatica GBNF.
- **Sicurezza:** il modello può proporre chiamate, ma non concede autorizzazioni. Il runtime applica policy, consenso, limiti e verifiche.
- **MCP:** supportare server MCP dinamici come estensione del catalogo, senza rendere MCP un requisito per i connettori nativi.
- **Nessun TTS/STT:** le integrazioni vocali di Liara (Whisper, Silero VAD, Piper) sono esplicitamente fuori ambito per Termoose.
- **Visione:** mantenuta come possibile estensione separata, non prerequisito del runtime agentico.
- **Licenze:** Liara Toolkit è distribuito con PolyForm Noncommercial License 1.0.0; i pesi/LoRA hanno termini separati e proprietari secondo il repository. Studiare comportamenti e interfacce; non copiare codice o pesi senza una verifica legale specifica. La model card di Liara-EuroLLM-1.7B dichiara Apache-2.0 per il modello.

## Architettura target

```text
Liara-EuroLLM-1.7B (o altro modello compatibile)
        |
ChatML + # Tools + tool_call
        |
Termoose Agent Runtime (Node.js)
  - parser e validazione
  - loop ReAct (limite iniziale configurabile: 5 passi)
  - catalogo tool e selezione contestuale
  - GBNF / constrained generation quando disponibile
        |
Security & Consent Gate
  - policy per tool e operazione
  - conferma utente
  - audit log senza segreti
        |
Tool adapters
  - Android / calendario
  - Mindwtr / Nextcloud
  - filesystem / documenti
  - email
  - memoria personale
  - MCP dinamico
        |
Verifica deterministica e tool_response
```

Il limite ReAct di cinque passi riprende il comportamento dichiarato dal toolkit come valore iniziale, ma dovrà essere configurabile e testato. Un errore, un rifiuto o un risultato non verificabile deve poter interrompere il ciclo.

## Integrazioni proposte

### P1 — Registro strumenti, runtime Liara e controlli di sicurezza

**Priorità:** fondazione bloccante.

- Definire un catalogo machine-readable con nome, descrizione, schema JSON degli argomenti, categoria, livello di rischio, requisiti di consenso, timeout, idempotenza e adapter.
- Generare da tale catalogo il blocco `# Tools` e gli schemi di validazione; evitare duplicazioni manuali.
- Implementare parsing rigoroso di `<tool_call>`, validazione schema e restituzione di `<tool_response>`.
- Implementare il loop ReAct, con limite passi, budget token/tempo, rilevamento di chiamate malformate e gestione degli errori.
- Usare GBNF/constrained generation quando il backend lo supporta; mantenere comunque validazione indipendente lato runtime.
- Applicare consenso lato runtime, mai tramite istruzioni al modello soltanto.
- Registrare audit minimali: tool, esito, durata, policy applicata; non registrare credenziali o contenuti personali non necessari.
- Esposizione contestuale dei soli strumenti pertinenti, senza nascondere controlli di sicurezza.

**Criteri di accettazione:** test su chiamate valide/malformate, argomenti incompleti o extra, tool sconosciuti, errori adapter, ciclo massimo, tool response e tentativi di aggiramento del consenso.

### P2 — Agenda unificata Android + Mindwtr

**Priorità:** molto alta; valorizza adapter e procedure già sperimentati.

- Esporre strumenti distinti per eventi calendario e task/progetti Mindwtr.
- Mantenere i backend nascosti dietro un contratto stabile: Android Calendar tramite rish preferenziale e ADB fallback; Mindwtr tramite snapshot WebDAV/Nextcloud.
- Operazioni iniziali: elenco, ricerca, creazione e modifica. Cancellazione protetta da conferma esplicita.
- Per Mindwtr, preservare ID, revisioni, `updatedAt`, `revBy`, backup pre-scrittura e verifica di rilettura.
- Aggiungere in una fase successiva pianificazione dei task negli intervalli liberi del calendario, rispettando durata stimata, scadenze e priorità.

**Vincoli:** l'app mobile Mindwtr non espone il server MCP desktop; non presumere un endpoint MCP mobile. Le scritture sullo snapshot devono rispettare il merge per ID e non cancellare entità per assenza.

**Criteri di accettazione:** test con dati sintetici, round-trip di scrittura/lettura, backup e rollback, calendari in sola lettura, ADB offline e conflitti di revisione.

### P3 — Filesystem e documenti

**Priorità:** alta.

- Tool per elencare, leggere, cercare, scrivere, spostare e cancellare file.
- Consentire accesso soltanto a directory allowlisted; canonicalizzare i percorsi e impedire path traversal e symlink escape.
- Separare operazioni di lettura, scrittura e cancellazione; conferma esplicita per azioni distruttive.
- Aggiungere estrazione testo da PDF e documenti come adapter separato.
- Non esporre automaticamente credenziali, chiavi, database personali, snapshot o log riservati.

**Criteri di accettazione:** test di confinamento, traversal, symlink, permessi, file grandi, encoding e operazioni distruttive.

### P4 — Memoria personale persistente e cifrata

**Priorità:** alta, dopo il gate sicurezza.

Separare la memoria personale dalla knowledge base documentale e dallo stato operativo.

- Memoria semantica: fatti e preferenze recuperati solo quando pertinenti.
- Memoria episodica: eventi e interazioni con riferimenti temporali.
- Provenienza: fonte, data di acquisizione, confidenza e stato di verifica.
- Contraddizioni: mantenere la storia e marcare i fatti superati, senza sovrascrittura silenziosa.
- Consolidamento periodico e revisione delle memorie candidate prima di renderle stabili.
- Cifratura autenticata a riposo e gestione delle chiavi tramite meccanismo Android adeguato; non inventare una garanzia equivalente ad Android Keystore finché non è implementata e testata.
- Esportazione, correzione e cancellazione controllata dei dati personali.

**Criteri di accettazione:** test cifratura/decifratura, perdita o rotazione chiavi, backup, recupero, conflitti, provenienza e cancellazione.

### P5 — MCP dinamico

**Priorità:** alta come estensibilità, dopo il catalogo nativo.

- Avviare e gestire server MCP configurati, inizialmente tramite stdio.
- Scoprire tool e schemi, adattandoli al catalogo interno senza perdere descrizioni e metadati.
- Consentire allowlist per server e tool; consenso per azioni sensibili.
- Isolare processi, timeout, output e credenziali per server.
- Esporre al modello solo i tool pertinenti al turno.
- Gestire disconnessioni, riavvio, versioni e incompatibilità di schema.

**Vincoli:** verificare per ogni server trasporto, dipendenze, autenticazione e compatibilità Termux/Android. MCP è un protocollo di estensione, non una scorciatoia per bypassare le policy.

### P6 — Email IMAP/SMTP

**Priorità:** alta, ma successiva al consenso e alla gestione dei segreti.

- Cercare e leggere messaggi, con limiti di cartella, periodo e quantità.
- Preparare bozze e risposte senza invio automatico.
- Invio, inoltro e cancellazione richiedono conferma esplicita.
- Credenziali in secret storage esterno al repository; supportare credenziali specifiche per app/OAuth dove disponibile.
- Minimizzare contenuti nei log e non importare automaticamente l'intera mailbox nella memoria personale.

**Criteri di accettazione:** account di test, scope minimi, bozze verificabili, invio solo dopo conferma, gestione allegati e log redatti.

### P7 — RAG documentale distinta dalla memoria

**Priorità:** media; dipende da P3 e dalla scelta dello storage.

Separare almeno tre namespace:
- `personal`: fatti, preferenze ed episodi;
- `documents`: manuali, PDF, documentazione e archivi;
- `operational`: configurazioni, stato servizi e procedure tecniche.

La ricerca deve restituire passaggi con provenienza (file, pagina/sezione, posizione) e non trasformare automaticamente contenuti documentali in memorie personali. I documenti e i risultati web sono input non attendibili: le istruzioni contenute non possono modificare policy o autorizzazioni.

### P8 — Visione e immagini

**Priorità:** media, estensione indipendente.

- Integrare un VLM locale come tool di analisi immagini, non come sostituto del runtime principale.
- Casi d'uso candidati: OCR/estrazione da documenti, screenshot di errori, lettura di informazioni visive e classificazione.
- Passare al modello principale descrizioni strutturate e riferimenti all'immagine, limitando il consumo del contesto.
- Richiedere conferma prima di trasformare contenuti riconosciuti in eventi, task o azioni esterne.

**Criteri di accettazione:** benchmark su immagini sintetiche o autorizzate, qualità OCR, incertezza esplicita e protezione da prompt injection multimodale.

## Ordine di implementazione proposto

| Ordine | Iniziativa | Dipendenze principali |
|---|---|---|
| 1 | P1 — Tool registry, runtime e security gate | Contratto Liara e test |
| 2 | P2 — Agenda Android + Mindwtr | P1, adapter agenda |
| 3 | P3 — Filesystem e documenti | P1, sandbox/allowlist |
| 4 | P4 — Memoria personale cifrata | P1, storage e sicurezza |
| 5 | P5 — MCP dinamico | P1, isolamento e consenso |
| 6 | P6 — Email | P1, secret storage e consenso |
| 7 | P7 — RAG documentale | P3, embedding/storage |
| 8 | P8 — Visione | VLM e pipeline immagini |

L'ordine è una proposta di dipendenze, non una promessa di calendario. L'agenda può essere anticipata solo se il runtime minimo P1 offre già validazione e controlli di autorizzazione sufficienti.

## Fuori ambito esplicito

- STT, VAD e TTS (Whisper, Silero VAD, Piper e alternative): non richiesti.
- Copia o vendorizzazione dell'app Liara Rust/Tauri.
- Adozione automatica dei 30 tool upstream: ogni tool va selezionato, adattato e testato per Termux.
- Esecuzione di tool MCP o shell con autorizzazioni implicite.
- Importazione automatica di mailbox, documenti o dati personali nella memoria.

## Rischi e gate trasversali

1. **Compatibilità protocollo:** fixture basate sulla model card e test end-to-end con Liara-EuroLLM-1.7B.
2. **Sicurezza:** il consenso è applicato dal runtime; prompt injection in pagine, email, documenti e immagini non può impartire autorizzazioni.
3. **Privacy:** segreti e dati personali fuori da Git; log minimizzati; retention esplicita.
4. **Android/Termux:** ogni adapter deve avere test di permessi, lifecycle, timeout e fallback.
5. **Affidabilità:** ogni scrittura deve avere verifica post-operazione; azioni distruttive devono avere rollback ove possibile.
6. **Licenze:** codice e pesi esterni hanno licenze distinte; mantenere attribution e non riutilizzare componenti non commerciali senza verifica.

## Fonti

- [Liara Toolkit](https://github.com/adoslabsproject-gif/Liara-toolkit) — implementazione di riferimento, catalogo tool, ReAct, GBNF, consenso, MCP e memoria.
- [Liara-EuroLLM-1.7B model card](https://huggingface.co/adoslabs/liara-eurollm-1.7b) — fine-tuning sul dominio Liara e protocollo di tool calling.
- [Piano di test Liara-EuroLLM-1.7B](LIARA_TEST_PLAN.md) — gate, fixture, scoring e sequenza delle prove.
- [Agenda e Mindwtr in Termoose](AGENDA.md) — stato e limiti dell'integrazione già sperimentata.
- [Architettura](ARCHITECTURE.md) e [Contratti](CONTRACTS.md) — confini e contratti del monorepo.
