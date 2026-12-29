# TAB — auditor read-only

**Stato:** CANONICO

**Stato della scheda:** aggiornata al 29 dicembre 2026.

## Ruolo

L'auditor read-only è un componente trusted separato dal codice della PR sottoposta a verifica. Acquisisce una fotografia bounded del repository e produce un report strutturato. Non è un dispatcher, non esegue il codice della PR e non apre i gate di esecuzione.

## Profili di controllo delle credenziali

Il controllo ordinario è proporzionato al rischio e viene usato per default:

- **`routine` (predefinito):** ricerca pattern riconoscibili di credenziali e assegnazioni sensibili nei contenuti testuali bounded; controlla i nomi e i percorsi sensibili. Non applica l'euristica generalista ad alta entropia. I file opachi/binari sono conteggiati e dichiarati in `secret_scan.skipped_binary_files`, ma non bloccano da soli il controllo ordinario. Un esito `passed` significa che i controlli ordinari sono passati sul contenuto testuale coperto; non è una certificazione forense né una scansione dei binari.
- **`deep` (opt-in):** aggiunge l'euristica ad alta entropia e mantiene il comportamento fail-closed quando file opachi/binari non possono essere analizzati. È la modalità da usare per anomalie concrete, integrazioni autenticate, configurazioni sensibili o verifiche approfondite.
- **Triage:** `--triage-secrets` resta un'operazione esplicita di livello approfondito e restituisce soltanto metadati redatti, mai i valori candidati.

Il cambio di profilo riguarda esclusivamente l'auditor one-shot. I controlli statici del consumer TAB continuano a usare lo scanner completo, incluse le euristiche ad alta entropia: la modifica non riduce i controlli sulle modifiche proposte tramite il bridge. Limiti di inventario, no-follow, pattern esatti, redazione, esclusione delle directory generate e controlli dei percorsi sensibili restano invariati.

## Profili di inventario bounded

Il profilo CLI predefinito standard mantiene i limiti storici: 5.000 file, 10.000 directory, profondità 64, 50 MiB aggregati e 1 MiB per file. L'aumento dei budget non è automatico.

Il profilo extended è un opt-in esplicito per repository noti più grandi:
- 5.000 file e 10.000 directory;
- profondità massima 64;
- 80 MiB aggregati;
- 5 MiB per singolo file.

Esempio: python -m coordination.worker.readonly_auditor --repo /percorso/assoluto/checkout --inventory-profile extended.

Nel profilo esteso, parser e scanner segreti lavorano in batch di massimo 10 MiB ciascuno, mantenendo anche il limite per-file di 5 MiB. Questo permette di coprire il contenuto testuale entro il budget dell'inventario senza aumentare il budget di ogni singola invocazione. Non rende scansionabili i file binari e non modifica i limiti del preflight PR-pinned o delle capability TAB. File binari rilevati restano esplicitamente blocked per il controllo secret-scan; un report blocked non va presentato come audit completo o clean. I profili sono limiti applicativi, non sandbox OS.

## Bundle R3.5.4

- Versione: `2026.12.14-r3.5.4`.
- Manifest: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-14-r3.5.4.json`.
- Source commit: `d094b8abb1d50a9a4992a8163b064770124da88d`.
- Worker tree: `0311cacc186d886c3dc36b63880d523c410b8b0e`.
- Allowlist: 9 moduli Python, 152.485 byte.
- `static_checks.py` è l'unico blob runtime diverso rispetto a R3.5.3; lo scanner mantiene pattern noti ed euristiche ad alta entropia.

## Bundle R3.5.5 — profilo esteso

- Versione: 2026.12.28-r3.5.5.
- Manifest: deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-28-r3.5.5.json.
- Source commit: 6bb5517f24acafbe54a9993fb8a59cd444d3237d.
- Worker tree: b2e3c086791d9ea15290124cc3db86faf4b35217.
- Allowlist: 9 moduli Python, 160.243 byte.
- Include il profilo extended opt-in e batch parser/secret-scan bounded da 10 MiB.
- Il profilo standard resta predefinito; persistenza report resta disabilitata nel preflight.

## Bundle R3.5.6 — inventario esteso e scansione risk-based

- Versione: 2026.12.28-r3.5.6.
- Manifest: deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-28-r3.5.6.json.
- Source commit: 315c501900bb9c39d29c3a3220ad36b35b1c09a9.
- Worker tree: fdbc4cd6e08d0fe1f4cbc85c6b215adf93fd9b84.
- Allowlist: 9 moduli Python, 164.044 byte.
- Include inventario extended opt-in, batch bounded da 10 MiB e profili secret-scan `routine`/`deep`.
- Le euristiche ad alta entropia restano attive nel consumer TAB e sono opt-in `deep` nell'auditor standalone.

R3.5.5 è stata installata su Termux il 29 dicembre 2026 e ha superato doctor e self-test nel profilo `audit-only`; è ammessa sia dal consumer cluster sia dal verifier legacy. R3.5.4 resta il default del verifier legacy. R3.5.6 è PREPARED nel repository, ma non risulta installata né verificata su Termux e resta esclusa dalle allowlist runtime.

## Installazione e preflight Termux

La verifica locale R3.5.5 del 29 dicembre ha confermato doctor `passed` e self-test `passed`, entrambi `audit-only`. L'installazione è versionata e non sostituisce R3.5.4; nessuna attivazione di polling, persistenza R5, publisher, Goose o task execution ne consegue.

Secondo l'evidenza registrata il 15 dicembre 2026, R3.5.4 è stato installato esplicitamente in una directory privata versionata. L'inventario indipendente ha verificato 9/9 file, 152.485 byte, nessun file extra e nessun symlink.

- Doctor `audit-only`: `passed`, 9/9 controlli.
- Self-test `audit-only`: `passed`, 5/5 controlli.
- Il dry-run del planner era non scrivente: nessuna mutazione del repository e nessun uso della rete.
- L'installazione non ha attivato polling, persistenza report, publisher, Goose o task execution.

L'entrypoint corretto è il modulo Python dichiarato dal manifest, non l'avvio diretto del file con import relativi.

## M1 — audit one-shot e pubblicazione del report

Il proprietario ha confermato che M1 è stata eseguita manualmente su Termux con il bundle R3.5.4 e che il report è stato pubblicato sulla PR [#167](https://github.com/FrancescoCognome/termoose/pull/167#issuecomment-7789675093).

- PR auditata: #167, head `eb16a9aa…`, base `e4c8ce4d…`.
- Esito del report: `findings`, con 8 controlli passati, 1 fallito e 3 finding.
- I tre finding `high-entropy-token` sono stati sottoposti a spot-check indipendente: i valori erano configurazione di modello, placeholder `KEY=local` e riferimenti documentali, non credenziali.
- La classificazione dei tre finding come falsi positivi è quindi supportata dallo spot-check; l'audit resta comunque `findings`, non `clean`.
- La label `tab:ready` è stata rimossa dopo la pubblicazione. La PR #167 è stata poi chiusa senza merge.

La prova dimostra un ciclo manuale read-only audit → report redatto su GitHub per quella PR. Non dimostra l'esecuzione del codice della PR, né autorizza audit automatici ricorrenti.

## B3 — audit read-only reale su PR #204

Il gate B3 è stato completato manualmente su Termux il 21 dicembre 2026 con il bundle R3.5.4. Claude ha accettato la receipt esistente come prova del ciclo audit → report su una PR reale, senza richiedere una seconda esecuzione dopo il merge F3.

- PR auditata: [#204](https://github.com/FrancescoCognome/termoose/pull/204), head `5a7ec8cc9c97081ccd37d16283ac5e504dbc55a9`, base `a18a76f829274d50aaae4c818d9c8c9cc4673d6f`.
- Receipt: [report pubblicato su GitHub](https://github.com/FrancescoCognome/termoose/pull/204#issuecomment-7922809573).
- Perimetro osservato: 300 file; 8 controlli PASS, 1 FAIL e 6 finding.
- Triage contestuale: [revisione dei sei finding](https://github.com/FrancescoCognome/termoose/pull/204#issuecomment-7926898565). Cinque hit `high-entropy-token` e un `credential-assignment` sono stati ricondotti a ID pubblico, etichette di link Markdown e fixture sintetica di test; non sono stati identificati valori di credenziali operative.
- **L'esito originale resta `findings`, con `secret-scan=failed`; non è un audit `clean`.** Il triage contestuale non ha modificato scanner, soglie, allowlist o receipt.
- La PR #204 è stata chiusa senza merge; #178 era la precedente candidata duplicata.

La prova dimostra l'audit read-only e la pubblicazione di una receipt per quella specifica revisione. Non dimostra audit ricorrenti, esecuzione del codice della PR, dispatcher generale o attivazione di Goose. La receipt resta valida per gli SHA indicati, non per un checkout successivo.

## R3.3/R3.4 — audit storico e accettazione del rischio residuo R4

Il report R3.4 del 11 dicembre documenta un audit read-only dello snapshot Termux identificato da HEAD `f037124555822b59598aed84946e3d575c47e35b`:

- 237 file inventariati e sottoposti a scansione; 134 candidati high-entropy su 96 righe.
- Il secret scan ha prodotto 48 finding euristici non soppressi; l'esito complessivo era `findings`, non `clean`.
- La review contestuale redatta dell'intero insieme di 134 candidati non ha identificato materiale di autenticazione nei contesti esaminati.
- Il proprietario ha accettato esplicitamente il rischio residuo, limitandolo a quello snapshot e a quel candidate set. Non sono state introdotte allowlist, soppressioni o riduzioni della soglia.

Questa accettazione non certifica l'assenza universale di segreti e non trasforma il report in `passed` o `clean`. Nuovi candidati, checkout modificati, contesti non esaminati o anomalie richiedono una nuova review. La scansione resta euristica e non esaustiva.

## R3.5.2 — limite storico della primitiva R5 su Termux

La verifica device-specifica R3.5.2 del 11 dicembre ha rilevato che, su quel runtime Termux, `os.link(..., dir_fd=...)` non era disponibile:

- Doctor: `blocked`, check `fs-dir_fd_link` bloccato.
- Self-test full: `blocked`; la pubblicazione atomica no-overwrite del report store non poteva completarsi.
- Nessun fallback a `rename`/overwrite è stato introdotto; R5 è rimasta fail-closed.

R3.5.4 ha successivamente superato doctor e self-test **audit-only**, ma quel profilo non verifica le primitive usate esclusivamente dalla persistenza R5. La disponibilità attuale di `os.link(..., dir_fd=...)` sul dispositivo è quindi **non verificata**: il risultato storico non va generalizzato né considerato risolto.

## R5 — implementazione repository distinta dalla verifica Termux

La persistenza privata R5 è implementata nel repository:

- `audit_report_store.py` e l'opzione CLI `--persist-report` sono presenti nella linea mantenuta.
- stdout-only resta il comportamento predefinito; la persistenza è opt-in, confinata alla directory privata prevista, con controlli no-follow e pubblicazione atomica no-overwrite.
- Un errore di storage deve produrre `blocked`, senza trasformare l'audit in `passed`.
- CI sulla head `9c868f525787a19082ff45090e9a638cc05e00b7`: push run #2127 e pull_request run #2128 SUCCESS.

L'audit R3.5.3 del 14 dicembre, eseguito con il vecchio pin dello scanner, ha restituito `findings` e non valida la nuova logica scanner della PR #154; per ripetere la verifica serve un bundle trusted pin-nato aggiornato. Questa evidenza prova implementazione e validazione CI del repository, non installazione o attivazione su Termux. Il bundle R3.5.2 da 28 moduli è stato installato ma è rimasto inattivo: doctor e self-test full hanno restituito `blocked` per la primitiva `os.link(..., dir_fd=...)` non disponibile. R3.5.4 è stata installata e verificata nel profilo audit-only; quel profilo non esercita la persistenza R5. La persistenza R5 non è quindi verificata né attiva su Termux. Una verifica device della persistenza richiede autorizzazione separata e un preflight full superato.


## V1-A — prova runtime anonima su PR reale (27 dicembre 2026)

La prova end-to-end manuale su Termux è stata completata sulla PR draft [#297](https://github.com/FrancescoCognome/termoose/pull/297), base `2a90a07422d3f1c825bfce58bbe034c79f58fec9`, head `137bac1e2c191d40845b62bd062a96b51b1bdc25`. Il fetch è stato anonimo e non ha letto credenziali.

- Prepare: `prepared`; workspace privata/detached, HEAD esatto, auditor preflight `passed`.
- Audit trusted: invocato con identità pin-nata coerente; 9 controlli e 3 findings; stato `findings`, exit code 1. Il risultato non è `passed` né `clean`.
- Receipt locale completata, self-reported e non pubblicata; nessun accesso GitHub o mutazione workspace nello stage audit.
- Nessun dispatch, polling, publisher, operazione label o Goose; nessun codice PR eseguito.

La receipt dello stage è intenzionalmente sanitizzata: contiene conteggi e stato, non il contenuto dei findings. Il report completo, se conservato, resta separato dalla receipt. La persistenza privata R5 viene eseguita dopo la validazione dell'identità pinned e dell'exit code; il read-back verifica il contenuto e il percorso privato senza esporre path locali.

Il consumer V1-A supporta due profili espliciti. Il default `private` richiede il self-test full dello store R5 e salva il report redatto con verifica di read-back. L'opzione locale `--no-report-persistence` seleziona il percorso senza persistenza: il preflight usa doctor e self-test `audit-only`; il successivo audit resta il normale trusted audit read-only con controlli pinned. Non scrive né legge lo store e non restituisce un report ID. La scelta è visibile nella preview TTY e vincolata al component digest e al grant; non può provenire dalla request GitHub. I profili non fanno fallback automatico l'uno all'altro.

Questa evidenza verifica il percorso manuale V1-A anonimo prepare → audit → receipt locale. Non verifica la persistenza R5, che resta opt-in e non verificata su Termux, né crash/power-loss, recovery end-to-end, concorrenza multiprocesso o pubblicazione.

## Triage contestuale dei findings V1-A — PR #311, 28 dicembre 2026

L'audit trusted sulla fixture PR #311 ha restituito 3 finding su 9 controlli e `exit_code=1`. Il triage dei tre contesti è stato effettuato leggendo i file esatti sul commit head `d05ed8d114da14ec2c9c731075436d2f263971f5`:

| File e riga | Finding | Triage contestuale |
|---|---|---|
| `archive/recovered-2026-11-22/goose-hybrid.sh:5` | `high-entropy-token` | Il candidato è l'assegnazione shell `GOOSE_LEAD_MODEL=openai/gpt-oss-120b`: il valore è un identificatore di modello, non una credenziale. L'euristica include il nome della variabile nel candidato ad alta entropia. |
| `docs/archive/KNOWLEDGE_BASE_AUDIT_2026-11-26.md:3` | `high-entropy-token` | Il candidato è il nome del file Markdown `REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27` nel testo di un collegamento; è un riferimento documentale, non un token. |
| `tests/coordination/test_readonly_auditor.py:562` | `credential-assignment` | La riga costruisce intenzionalmente il payload sintetico `API_KEY="{credential_value}"` per verificare che una sottostringa `synthetic-no-secret` non esenti un valore credenziale composto. È una fixture del test dello scanner, non una credenziale operativa. |

Nel contenuto e nel contesto di questi tre candidati non è stata identificata una credenziale operativa. Questa valutazione è un triage contestuale limitato ai tre finding e a quel commit; non prova l'assenza universale di segreti. **L'esito originale resta `findings`, con `secret-scan=failed`; non viene riclassificato come `clean`.** Non sono state modificate soglie, pattern, allowlist o receipt e non sono state introdotte soppressioni.

La prova Termux V1-A del 28 dicembre ha usato `--no-report-persistence`: non ha letto né scritto lo store R5. Una verifica separata del bundle R3.5.4, eseguita sullo stesso dispositivo il 28 dicembre con `--doctor --profile full`, ha restituito `blocked`: 13 controlli disponibili sono passati, mentre `fs-dir_fd_link` è risultato `unavailable`. Il codice R5 richiede `os.link(..., src_dir_fd=..., dst_dir_fd=...)` per pubblicare atomicamente senza sovrascrivere; non è previsto un fallback a `rename` o overwrite. Il comando di verifica concatenava doctor e self-test con `&&`, quindi il self-test full non è stato eseguito dopo l'uscita non-zero del doctor. Non risultano quindi prove di round-trip R5 sul dispositivo. La persistenza privata R5 resta IMPLEMENTED/TESTED in CI ma BLOCKED su questo runtime Termux; il profilo audit-only resta distinto e non certifica la persistenza. Non indebolire la primitiva per ottenere un esito positivo.

## CI e limiti di provenienza

La CI pubblica della PR [#1](https://github.com/FrancescoCognome/termoose-public/pull/1) ha verificato una selezione curata della linea R3.5.3. Non certifica automaticamente il bundle privato R3.5.4, il repository privato completo, Termux o l'isolamento OS.

La CI privata sulla baseline consolidata e sulla PR #174 è una verifica distinta. Non sostituisce le prove locali su Termux.

## Lavoro residuo

1. Valutare una distinta installazione locale di R3.5.6 su Termux, con autorizzazione esplicita e doctor/self-test `audit-only`; fino ad allora R3.5.4 resta la versione installata/verificata.
2. Mantenere le regressioni positive/negative sullo scanner; non abbassare soglie né introdurre esclusioni ampie senza prove.
3. Mantenere separato il comportamento stdout-only dell'auditor standalone dalla persistenza locale richiesta dal consumer V1-A; verificare su Termux il round-trip R5 e le primitive atomiche prima di dichiarare la persistenza runtime PASSED.
4. Non ripetere M1 come se fosse ancora da eseguire: è una prova completata e documentata.
5. Qualunque nuovo audit su checkout reale richiede una scelta esplicita del checkout e autorizzazione separata; nessun polling o audit automatico è attivo.
## Fonti storiche

I documenti di dettaglio sono stati rimossi dalla tree corrente dopo la distillazione; restano consultabili al commit F5(a) precedente a questa tranche:

- [Audit R3.4 e decisione R4](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md).
- [Verifica device R3.5.2](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/TAB_READ_ONLY_AUDITOR_R3_5_2_TERMUX_2026-12-11.md).
- [Triage R3.3 dei 134 candidati](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/TAB_SECRET_TRIAGE_R3_3_2026-12-11.md).
- [Design e piano di verifica R5](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/TAB_READ_ONLY_AUDITOR_R5_REPORT_PERSISTENCE_DESIGN_2026-12-11.md).
- [Triage PR verifier del 14 dicembre](https://github.com/FrancescoCognome/termoose/blob/cdb2dd6d78adfec6bc33f0977d4b196ebe1b7fa5/docs/TAB_SECRET_TRIAGE_2026-12-14.md).

