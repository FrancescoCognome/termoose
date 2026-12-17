# Roadmap

## Piano esecutivo corrente

La sequenza operativa aggiornata, con priorità, dipendenze, checklist e criteri di accettazione, è in [EXECUTION_ROADMAP_2026-11-27.md](EXECUTION_ROADMAP_2026-11-27.md). Questo documento conserva la roadmap architetturale per fasi; il piano esecutivo ha precedenza nell'ordinamento del lavoro e distingue i gate documentali, CI e runtime.

## Priorità operativa TAB — 10 dicembre 2026

La roadmap specifica per TAB Read-Only Auditor è in [TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md](TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md). Le tranche R0–R6 hanno precedenza per il workstream TAB: auditor indipendente dal task lifecycle, controlli trusted, pre-validazione deployment, prova Termux autorizzata, report privati e solo in seguito devtools controllati. Goose invocation/execution restano gate separati e chiusi.

## Regola

La roadmap è una sequenza di fasi con gate di verifica. Non implica che le fasi precedenti siano concluse in runtime. La priorità corrente è strutturare il repository e preparare il ciclo sviluppo/deployment; l'audit dei flussi dati e Rizzo-PII vengono dopo le fondazioni.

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