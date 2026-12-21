# TAB — documentazione operativa

**Ruolo:** indice della documentazione corrente del Termoose Agent Bridge (TAB).  
Per lo stato live di PR, branch, commit e CI consultare GitHub; questa scheda descrive il perimetro funzionale e i limiti permanenti.

Questa documentazione distilla le specifiche e gli audit TAB precedenti. Gli originali datati restano conservati come evidenza storica finché la copertura non sarà verificata; non sono stati spostati né cancellati in questa tranche.

## Scopo e direzione

TAB collega GitHub e Termux in un ciclo supervisionato:

1. GitHub ospita codice e richieste di lavoro tracciabili, identificati da repository, PR e SHA.
2. Termux verifica localmente identità, integrità, policy e operation ID ammessi.
3. Un dispatcher locale trusted risolve le operazioni dichiarative in capability predefinite.
4. Le operazioni autorizzate producono risultati minimizzati, legati agli SHA effettivamente verificati.
5. Il publisher separato restituisce receipt e, in futuro, soltanto artefatti ammessi.

Il modello completo è l'obiettivo architetturale, non una capacità già attiva. Le richieste GitHub non sono autorizzazioni locali.

## Stato verificato al 18 dicembre 2026

### Bridge GitHub–Termux

- **Implementato in main:** comando manuale approved smoke introdotto dalla PR [#172](https://github.com/FrancescoCognome/termoose/pull/172), integrata nel commit `5253d54e…`.
- **Prova ristretta:** il proprietario ha riferito l'esecuzione manuale su Termux della PR #173; la receipt GitHub riporta `passed`, piattaforma Android e nonce corrispondente ([receipt](https://github.com/FrancescoCognome/termoose/pull/173#issuecomment-7803402564)). La PR #173 è stata chiusa senza merge. La prova riguarda esclusivamente i byte approvati dal blob SHA `f42fc4630badf6df64906644c733737524ac0e88`.
- **Non dimostrato:** esecuzione sicura di codice PR arbitrario, dispatcher generale, polling, dispatch automatico, autorizzazione persistente, isolamento OS o egress controllato.
- **Hardening del comando:** il preflight verifica entrambi i token prima della worktree; il read token viene rimosso dai riferimenti del client prima dell'esecuzione e nessuna credenziale passa al processo figlio. Lock e marker persistenti impediscono tentativi simultanei o retry automatici per la stessa revisione. Il publisher usa un'allowlist locale di endpoint, metodi e payload; receipt e report sono verificati con read-back esatto anche dopo risposte ambigue. La rimozione di `tab:ready` avviene soltanto dopo receipt verificata. I controlli CI sono mock/offline e non dimostrano permessi API effettivi o runtime Termux.
- **Publisher:** commenti e receipt redatti; upload generale di artefatti non implementato/verificato.

### Auditor read-only

- Bundle R3.5.4 installato su Termux; integrità 9/9 file e 152.485 byte verificata.
- Doctor `audit-only`: 9/9 controlli superati. Self-test `audit-only`: 5/5 superati.
- M1 è stata eseguita manualmente dal proprietario con esito `findings`, non `clean`: 8 controlli passati, 1 fallito e 3 finding. Il report è stato pubblicato sulla PR #167. I tre finding ad alta entropia sono stati esaminati e classificati come falsi positivi; ciò non equivale a una scansione senza finding.
- L'uso M1 è stato one-shot. Non è stato attivato un servizio o un ciclo continuo dell'auditor.

### Gate e capability

- `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False`.
- `GOOSE_INVOCATION_GATE_PASSED = False`.
- `GOOSE_EXECUTION_GATE_PASSED = False`.
- Goose resta opzionale e hard-disabled.
- Polling, webhook, timer, dispatch generale e task execution remota non sono attivi.
- Worktree, timeout e ambienti ridotti non sono sandbox OS; i processi sotto lo stesso UID Termux possono raggiungere le risorse consentite a quell'UID.

## Documenti canonici

- [Bridge e percorso implementato](BRIDGE.md)
- [Auditor read-only](AUDITOR.md)
- [Modello di sicurezza e autorizzazioni](SECURITY.md)
- [Android companion bridge](ANDROID_COMPANION.md)
- [Roadmap generale](../ROADMAP.md)
- [Decisioni approvate](../DECISIONS.md)
- [Piano di manutenzione documentale](../REPOSITORY_HYGIENE_PLAN.md)

## Provenienza e prevalenza

Le specifiche, gli audit e gli snapshot storici TAB sono tracciati nel catalogo documentale; possono contenere stati superati e non sono fonti operative. Per le decisioni prevale `docs/DECISIONS.md`, per le priorità `docs/ROADMAP.md`, per il bridge questa scheda e `BRIDGE.md`. Lo stato live di PR, branch e CI va sempre verificato su GitHub. Discussione di verifica: [PR #163](https://github.com/FrancescoCognome/termoose/pull/163).# TAB — documentazione operativa

**Ruolo:** indice della documentazione corrente del Termoose Agent Bridge (TAB).  
Per lo stato live di PR, branch, commit e CI consultare GitHub; questa scheda descrive il perimetro funzionale e i limiti permanenti.

Questa documentazione distilla le specifiche e gli audit TAB precedenti. Gli originali datati restano conservati come evidenza storica finché la copertura non sarà verificata; non sono stati spostati né cancellati in questa tranche.

## Scopo e direzione

TAB collega GitHub e Termux in un ciclo supervisionato:

1. GitHub ospita codice e richieste di lavoro tracciabili, identificati da repository, PR e SHA.
2. Termux verifica localmente identità, integrità, policy e operation ID ammessi.
3. Un dispatcher locale trusted risolve le operazioni dichiarative in capability predefinite.
4. Le operazioni autorizzate producono risultati minimizzati, legati agli SHA effettivamente verificati.
5. Il publisher separato restituisce receipt e, in futuro, soltanto artefatti ammessi.

Il modello completo è l'obiettivo architetturale, non una capacità già attiva. Le richieste GitHub non sono autorizzazioni locali.

## Stato verificato al 18 dicembre 2026

### Bridge GitHub–Termux

- **Implementato in main:** comando manuale approved smoke introdotto dalla PR [#172](https://github.com/FrancescoCognome/termoose/pull/172), integrata nel commit `5253d54e…`.
- **Prova ristretta:** il proprietario ha riferito l'esecuzione manuale su Termux della PR #173; la receipt GitHub riporta `passed`, piattaforma Android e nonce corrispondente ([receipt](https://github.com/FrancescoCognome/termoose/pull/173#issuecomment-7803402564)). La PR #173 è stata chiusa senza merge. La prova riguarda esclusivamente i byte approvati dal blob SHA `f42fc4630badf6df64906644c733737524ac0e88`.
- **Non dimostrato:** esecuzione sicura di codice PR arbitrario, dispatcher generale, polling, dispatch automatico, autorizzazione persistente, isolamento OS o egress controllato.
- **Hardening del comando:** il preflight verifica entrambi i token prima della worktree; il read token viene rimosso dai riferimenti del client prima dell'esecuzione e nessuna credenziale passa al processo figlio. Lock e marker persistenti impediscono tentativi simultanei o retry automatici per la stessa revisione. Il publisher usa un'allowlist locale di endpoint, metodi e payload; receipt e report sono verificati con read-back esatto anche dopo risposte ambigue. La rimozione di `tab:ready` avviene soltanto dopo receipt verificata. I controlli CI sono mock/offline e non dimostrano permessi API effettivi o runtime Termux.
- **Publisher:** commenti e receipt redatti; upload generale di artefatti non implementato/verificato.

### Auditor read-only

- Bundle R3.5.4 installato su Termux; integrità 9/9 file e 152.485 byte verificata.
- Doctor `audit-only`: 9/9 controlli superati. Self-test `audit-only`: 5/5 superati.
- M1 è stata eseguita manualmente dal proprietario con esito `findings`, non `clean`: 8 controlli passati, 1 fallito e 3 finding. Il report è stato pubblicato sulla PR #167. I tre finding ad alta entropia sono stati esaminati e classificati come falsi positivi; ciò non equivale a una scansione senza finding.
- L'uso M1 è stato one-shot. Non è stato attivato un servizio o un ciclo continuo dell'auditor.

### Gate e capability

- `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False`.
- `GOOSE_INVOCATION_GATE_PASSED = False`.
- `GOOSE_EXECUTION_GATE_PASSED = False`.
- Goose resta opzionale e hard-disabled.
- Polling, webhook, timer, dispatch generale e task execution remota non sono attivi.
- Worktree, timeout e ambienti ridotti non sono sandbox OS; i processi sotto lo stesso UID Termux possono raggiungere le risorse consentite a quell'UID.

## Documenti canonici

- [Bridge e percorso implementato](BRIDGE.md)
- [Auditor read-only](AUDITOR.md)
- [Modello di sicurezza e autorizzazioni](SECURITY.md)
- [Android companion bridge](ANDROID_COMPANION.md)
- [Roadmap generale](../ROADMAP.md)
- [Decisioni approvate](../DECISIONS.md)
- [Piano di manutenzione documentale](../REPOSITORY_HYGIENE_PLAN.md)

## Fonti storiche da cui è stata distillata questa documentazione

- `TAB_INTEGRATION_READINESS.md` — cronologia cumulativa, snapshot iniziale 28 novembre e addenda successivi.
- `TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md` — roadmap R0–R6 dell'auditor e addenda R3.5.x.
- `TAB_GOOSE_SECURITY_GATE.md` — rischio same-UID e gate Goose.
- `TAB_ANDROID_TERMUX_AM_FIX_2026-12-09.md` — diagnosi del trasporto Android/Termux.
- `TAB_READ_ONLY_AUDITOR_R3_5_4_REPOSITORY_2026-12-14.md` — pin, installazione e preflight R3.5.4.
- Discussione di verifica: [PR #163](https://github.com/FrancescoCognome/termoose/pull/163).

Gli snapshot conservano la provenienza e possono contenere stati superati. Per le priorità prevale `docs/ROADMAP.md`; per le decisioni prevale `docs/DECISIONS.md`; per lo stato live di GitHub occorre una nuova verifica delle risorse.