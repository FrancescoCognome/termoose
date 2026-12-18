# Roadmap

## Piano esecutivo corrente

Questa sezione governa le priorità e i gate correnti. Gli audit e le roadmap datate conservano la provenienza storica e non prevalgono sullo stato live. Il [modello di rischio](THREAT_MODEL.md) definisce la priorità di prevenzione degli errori; non apre gate runtime.

## Priorità operative correnti — 17 dicembre 2026

**P0 — affidabilità del bridge supervisionato GitHub → Termux → GitHub.** La prova manuale fixed-byte della PR #173 dimostra un round-trip ristretto con receipt; non dimostra il verifier generale, un dispatcher general-purpose, polling o esecuzione arbitraria. L'obiettivo immediato è un percorso limitato, osservabile, recuperabile e legato agli SHA esatti.

**P0 — threat model e contenimento degli errori.** Classificare le operazioni per rischio, introdurre preflight, dry-run, conferme graduate, backup/rollback, idempotenza, recovery e limiti. La resistenza a un attaccante determinato same-UID non è il requisito primario, ma il rischio residuo resta dichiarato e gli input esterni restano non attendibili.

**Stato verificato e limiti:**
- PR #181: draft aperta, non integrata; candidata a consolidare #174 e #179 (lock/marker, preflight token, receipt e cleanup `tab:ready`). CI Linux/offline sulla head corrente **SUCCESS**: router 111/111 e TAB 488/488. Restano da verificare i permessi effettivi publisher `issues:write`, la race residua GET→POST, la concorrenza cross-device e il comportamento su Termux.
- PR #174 e #179 restano aperte come PR sorgente; non vanno integrate separatamente mentre #181 è in revisione.
- PR #175: draft aperta, non integrata; CI sulla head corrente superata. Catalogo nominalmente classificato, ma la review sostanziale dei contenuti non è completa.
- Smoke manuale fixed-byte PR #173: prova reale circoscritta con receipt GitHub; non abilita altri byte, operazioni o gate.
- Auditor read-only R3.5.4: installato e verificato con doctor/self-test audit-only secondo evidenze documentate; inattivo e non autorizzato su checkout reale.
- Dispatcher generale: non considerarlo pronto finché il contratto operation ID/parametri, le capability locali e il recovery non sono implementati e verificati.
- Goose: facoltativo, hard-disabled e non necessario al primo ciclo.

**Sequenza di consegna:**
1. Formalizzare e revisionare il threat model basato su error containment.
2. Ottenere la review indipendente della PR consolidata #181 e della documentazione #175; #174 e #179 restano PR sorgente e non vanno unite separatamente mentre #181 è in revisione.
3. Chiudere le incoerenze documentali sullo stato reale delle prove e mantenere il catalogo con distinzione tra classificazione e review sostanziale.
4. Consolidare il contratto delle operazioni: ID, schema, classe di rischio, target, precondizioni, effetti, autorizzazione, timeout e risultato.
5. Rendere affidabili receipt e recovery: idempotenza, esiti incerti, marker, permessi publisher e riconciliazione.
6. Completare il percorso read-only one-shot e verificarlo su Termux con autorizzazione esplicita; non eseguire codice PR arbitrario.
7. Solo dopo criteri e autorizzazioni separati, valutare operazioni locali circoscritte e reversibili.
8. In una fase successiva, rendere Termoose autonomo dal trasporto: task store locale, memoria/stato persistente, dispatcher indipendente dal provider, funzionamento offline e sincronizzazione senza duplicazioni.
9. Scollegare GitHub soltanto dopo prove offline e di recovery; GitHub diventa un connettore opzionale, non una dipendenza del motore operativo.

**Gate invariati:** nessun task remoto costituisce autorizzazione; operation ID allowlisted e parametri tipizzati; nessuna shell/argv/script arbitrari remoti; policy locale non modificabile dal task; segreti non ereditati dai processi figli; timeout/output cap; report minimizzati; publisher separato. Polling, webhook, scheduler, dispatch generale, esecuzione automatica di codice PR, Goose e modifiche al dispositivo restano disabilitati finché i rispettivi gate e autorizzazioni non sono verificati.

La pulizia documentale procede per tranche e non deve diventare un refactor generalizzato. La CI Linux verifica soltanto il contenuto pubblicato e non certifica Termux, Android, isolamento OS o comportamento runtime.

## Regola

La roadmap descrive una sequenza di risultati verificabili, non una previsione percentuale. Ogni fase richiede criteri di accettazione, evidenze, limiti noti e rollback. La riduzione del requisito di isolamento contro attaccanti intenzionali non rimuove i controlli contro errori, input remoti errati o perdita accidentale di dati.

## Fase -1 — Fondazioni del repository

- Adottare il monorepo modulare e fissare confini tra apps, packages, integrations e deploy.
- Separare codice proprietario da progetti esterni; definire adapter e contratti versionati.
- Stabilire configurazioni per ambiente, test sintetici e procedure di deployment/rollback.
- Migrare componenti solo dopo confronto con sorgenti live e test di regressione.

**Gate:** struttura e convenzioni documentate; CI valida manifest e sorgenti; nessuna promozione di snapshot storici senza verifica.

## Fase 0 — Baseline e audit

- Inventario runtime Termux, router, Goose, provider, porte, processi e script.
- Mappa dei flussi dati: richiesta, tool call, output, log, file e risposte.
- Verifica ZDR per ogni provider remoto.
- Verifica filtri/redazioni già presenti.
- Definizione dati da anonimizzare e casi di trasformazione reversibile.

**Gate:** mappa flussi e test baseline riproducibili.

## Fase 1 — Rizzo-PII

- Valutare runtime e interfaccia HTTP.
- Definire policy per dati personali e tecnici.
- Integrare nel punto corretto del percorso remoto, non tra utente e Kai.
- Preservare mapping locale solo se necessario e protetto.
- Testare falsi positivi/negativi, numeri, nomi, percorsi e codice.
- Verificare che log/errori non reintroducano dati originali.

**Gate:** test automatici e prova end-to-end con dati sintetici.

## Fase 2 — Uso quotidiano e osservabilità

- Comandi status/stop/avvio e controllo processi.
- Cold start, timeout, wake lock e processi orfani.
- Metriche router/modelli.
- Regressione guardia sicurezza, streaming e conferme.
- Analisi log d1 shadow e promozione graduale delle decisioni validate.

**Gate:** sessioni ripetibili e recovery documentato.

## Fase 3 — Offline/notturno e senior locale

- Preparare Spark-X2.6-4B e script di avvio/stop.
- Benchmark MiniCPM vs Spark e candidati.
- Policy offline e degradazione senza rete.
- Copertura guardia anche per streaming.
- Non caricare modelli pesanti oltre il budget RAM.

**Gate:** task offline verificati con rollback.

## Fase 4 — Specialisti

Integrare agenda, AILO, traduzione, matematica, embedding e altri specialisti secondo casi d'uso reali. Ogni integrazione richiede contratto API, preset, test e fallback.

## Fase 5 — Knowledge Base e autosufficienza

Agentic File Search locale, RAG con provenance, wiki strutturata (SiYuan/Graphify da valutare), Mirage per conoscenze Goose/Kai, ciclo errore-diagnosi-patch-test-formalizzazione.

## Fase 6 — Prompt, lingua e collaborazione

Prompt Manager statico e misurato, poi dinamico; Language Manager con benchmark; Conversation Manager con fork/stato; Council selettivo e verifiche indipendenti.

## Fase 7 — TermSearch

Aggregatore hybrid AILO + motori web + Qwen 3.5 0.8B + dossier con fonti, secondo le decisioni del progetto.

## Proposta trasversale — Runtime Liara e integrazioni personali

La proposta generale è in [LIARA_INTEGRATION_PROPOSAL.md](LIARA_INTEGRATION_PROPOSAL.md); la progettazione teorica di recupero è in [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md), mentre l'analisi delle prove storiche è in [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md) e il protocollo ripetibile è in [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md). È una direzione candidata, non una fase già avviata.

Ordine di dipendenze suggerito:
1. Runtime compatibile Liara-EuroLLM-1.7B: catalogo tool unico, ChatML, `# Tools`, `<tool_call>`/`<tool_response>`, loop ReAct, validazione e security/consent gate.
2. Agenda Android + Mindwtr.
3. Filesystem confinato e strumenti documentali.
4. Memoria personale cifrata e con provenienza.
5. MCP dinamico con allowlist e isolamento.
6. Email IMAP/SMTP con invio subordinato a conferma.
7. RAG documentale distinta dalla memoria personale.
8. Visione locale come estensione indipendente.

STT, VAD e TTS sono esplicitamente fuori ambito. L'implementazione resta subordinata a test di compatibilità, sicurezza, privacy e Termux; non si importa né vendorizza l'app Liara.

## Lavoro specifico su Liara

L'analisi dei difetti, la progettazione teorica e il protocollo di test sono in [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md), [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md) e [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md), tracciati nell'[issue #13](https://github.com/FrancescoCognome/termoose/issues/13).

Sequenza obbligatoria: completare Fase 0 documentale (contratto GGUF, prompt, catalogo e provenienza); verificare inventario Termux e memoria senza modifiche; eseguire T0 caricabilità/stabilità; soltanto dopo T1-T8 con tool mock e dati sintetici. Nessuna scrittura reale agenda/Mindwtr durante i benchmark. Un prototipo Node.js isolato è ammesso solo dopo i criteri di accettazione. Nessuna scrittura agenda deve dipendere da parametri Liara non validati e non verificati rispetto al messaggio originale.

## Criteri di avanzamento

Servono test ripetibili, esito verificato, limiti noti, rollback, documentazione aggiornata e separazione tra stato runtime e repository.