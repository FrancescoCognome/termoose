# Struttura del repository

**Stato:** architettura approvata; struttura target iniziale.  
**Decisione:** il repository `termoose` è la fonte ufficiale del codice sviluppato direttamente per Segretar IA. Lo slug e il nome della directory di checkout restano invariati durante la transizione. I progetti esterni restano dipendenze separate, versionate e integrate tramite adapter.

## Obiettivi

- Separare applicazioni eseguibili, librerie riusabili, integrazioni esterne e deployment.
- Consentire sviluppo e test indipendenti senza trasformare il progetto in microservizi.
- Mantenere contratti interoperabili tra componenti Python, Node.js e strumenti Android.
- Rendere Termux un target di deployment, non il luogo in cui risiede la sola copia del codice.
- Conservare la provenienza di snapshot storici e migrazioni.

## Struttura target

```text
termoose/
├── apps/
│   ├── router/                 # Router operativo Goose
│   └── agenda/                 # Adapter Mindwtr e calendario Android
├── packages/
│   ├── contracts/              # JSON Schema e contratti versionati
│   ├── python/                 # Librerie condivise Python, solo se riusate
│   └── node/                   # Librerie condivise Node.js, solo se riusate
├── integrations/
│   ├── goose/                  # Configurazione e adapter Goose
│   ├── termsearch/             # Adapter e profilo Segretar IA per TermSearch
│   └── android/                # Bridge e adapter Android
├── config/
│   ├── models/                 # Cataloghi e preset dei modelli
│   ├── providers/              # Configurazioni non segrete dei provider
│   └── profiles/               # Profili development/test/termux
├── deploy/
│   └── termux/
│       ├── install/
│       ├── update/
│       ├── rollback/
│       └── health/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── scripts/                    # Tooling di manutenzione e validazione repo
├── docs/
│   ├── architecture/
│   ├── decisions/
│   ├── development/
│   └── deployment/
└── archive/                    # Snapshot storici non eseguibili per default
```

Le directory sono confini organizzativi, non una richiesta di creare subito un package o un servizio per ognuna. I README nelle directory iniziali ne documentano lo scopo; il codice verrà introdotto solo quando sarà disponibile una sorgente verificata e un caso d'uso concreto.

## Responsabilità e confini

| Area | Responsabilità | Non deve contenere |
|---|---|---|
| `apps/` | Processi applicativi eseguibili e relativi entrypoint | Copie vendorizzate di progetti esterni |
| `packages/contracts/` | Schemi, tipi e formati interoperabili | Logica di business o segreti |
| `packages/python/`, `packages/node/` | Codice riusabile nella rispettiva runtime | Wrapper creati solo per anticipare possibili riusi |
| `integrations/` | Adapter, configurazioni e patch specifiche per sistemi esterni | Fork completi non necessari |
| `config/` | Configurazioni versionabili, preset ed esempi | Token, password, dati personali o configurazioni host-specifiche |
| `deploy/` | Installazione, aggiornamento, health check e rollback | Sorgenti applicativi duplicati |
| `tests/` | Test isolati, integrazione e fixture sintetiche | Dati personali o credenziali reali |
| `archive/` | Materiale storico con provenienza e hash | Sorgenti implicitamente promossi in produzione |

## Regole di implementazione

1. **Monorepo modulare, non microservizi per principio.** Un componente resta una libreria o modulo interno finché non esistono ragioni misurabili per separarne il processo.
2. **Runtime indipendenti.** Python e Node.js mantengono dipendenze e strumenti propri. Non introdurre un unico package manager artificiale per tutto il repository.
3. **Contratti language-neutral.** Le interfacce tra runtime usano JSON Schema versionati, payload JSON e protocolli documentati. Evitare import incrociati tra linguaggi.
4. **Adapter ai confini.** Goose, TermSearch e Android si integrano attraverso adapter espliciti. Il codice upstream resta nei rispettivi repository.
5. **Configurazione esterna.** Il repository contiene default sicuri ed esempi; segreti e valori specifici del dispositivo sono in file locali esclusi da Git o variabili d'ambiente.
6. **Deployment ripetibile.** Ogni procedura deve prevedere preflight, backup quando necessario, verifica post-operazione e rollback.
7. **Verifica prima della migrazione.** Nessun file archiviato o codice estratto da conversazioni diventa automaticamente sorgente attiva.
8. **Migrazione incrementale.** Spostare un componente per volta, mantenendo hash/provenienza, test e compatibilità temporanea dei percorsi.
9. **Niente astrazioni speculative.** Creare un package condiviso solo quando almeno due componenti hanno un reale bisogno dello stesso comportamento.

## Convenzioni

- Nomi file e directory: `kebab-case`, salvo convenzioni imposte dal linguaggio o dall'upstream.
- Ogni applicazione: README con scopo, entrypoint, configurazione, dipendenze, test, avvio e rollback.
- Ogni integrazione esterna: URL upstream, versione/commit, licenza, superficie adattata e test di compatibilità.
- Ogni contratto: versione esplicita, esempi validi e invalidi, test di schema e regole di compatibilità.
- Ogni decisione strutturale: voce in `docs/DECISIONS.md` con stato e conseguenze.

## Fasi di adozione

1. Approvare la struttura e le regole (questa tranche).
2. Inventariare sorgenti locali e archiviate; distinguere codice attivo, storico e non verificato.
3. Definire i contratti minimi e i test di compatibilità prima di migrare i componenti.
4. Il router ha ora un'implementazione mantenuta in `apps/router/` con adapter HTTP e composition root; completare i ProcessSpec specifici del dispositivo e la verifica Goose prima di qualunque promozione. L'agenda resta da migrare dopo confronto con gli artefatti Termux, revisione e test di regressione.
5. Aggiungere adapter e profili di configurazione per Goose, TermSearch e Android.
6. Implementare deployment Termux con install/update/health/rollback.
7. Ampliare CI con test specifici per ogni componente e controlli sugli artefatti.

## Stato iniziale

Il router mantenuto in `apps/router/` comprende ora HTTP adapter, composition root, dispatcher request-level, planner, client d1, trasporti OpenAI-compatible locali/Groq, budget TPM, supervisor subprocess e policy/guardie request-response. CI verifica i moduli e un flusso HTTP end-to-end su loopback con servizi simulati. Restano da fornire ProcessSpec reali per Termux, verificare la compatibilità con Goose installato e preparare deployment/rollback; nessun processo o file del telefono è stato modificato. L'agenda resta uno snapshot storico in `archive/recovered-2026-11-22/`; TermSearch resta un repository esterno con checkout locale separato. Le directory target non implicano che tutti i componenti siano già installati. I contratti in `packages/contracts/v1/` sono proposte versionate; il mapping a producer e consumer reali deve essere dimostrato da adapter e test.
