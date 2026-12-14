# TAB secret triage — PR verifier snapshot (14 dicembre 2026)

**Stato:** revisione semantica statica provvisoria. Non equivale a un audit clean e non modifica il risultato registrato dal worker.

## Ambito e provenienza

La revisione riguarda l'audit read-only della PR privata #149, HEAD `c4c15526bdb685386403a785be5a8755885dcf67`, generato il 14 dicembre 2026 alle 11:57:41 UTC. Il checkout verificato era pulito.

- Inventario: 291 file, 55 directory, 2.564.143 byte; nessun file saltato dall'inventario.
- Secret scan: 291 file analizzati, un archivio gzip analizzato in memoria, zero binari saltati.
- Finding: 71, non troncati — 70 `high-entropy-token` e un `credential-assignment`.
- Candidati high-entropy: 176 — 102 `repository-reference`, 73 `ambiguous-context`, uno `credential-context`.

I valori candidati non sono riportati né conservati in questo documento.

## Revisione semantica dei finding

Sono stati confrontati tutti i percorsi e le righe dei 71 finding con il codice e la documentazione della HEAD indicata. I contesti osservati sono riconducibili a:

1. **Percorsi di modelli e artefatti:** nomi di file GGUF nei launcher storici, in `config/models.yaml` e nella documentazione dei modelli.
2. **Riferimenti Git:** ref di branch/claim nei test dell'adapter, identificatori commit/tree e pin descritti nella documentazione.
3. **Riferimenti a file e documenti:** nomi di file Markdown/JSON, link interni, manifest e riferimenti a snapshot documentali.
4. **Espressioni di codice:** argomenti keyword e assegnazioni tra identificatori, per esempio limiti numerici, digest attesi e commit già rappresentati da variabili.
5. **Fixture sintetiche:** valori ad alta entropia costruiti nei test dell'auditor e dello scanner per verificare redazione e classificazione.
6. **Valore esplicitamente fittizio:** esempio documentale che contiene il marker `synthetic-no-secret`.

Il finding `credential-assignment` in `tests/coordination/test_readonly_auditor.py` riguarda la costruzione di un file `.env` temporaneo per un test. La regola intercetta l'espressione di concatenazione usata per scrivere il campo `API_KEY`; il valore sorgente è un marker di test, non una credenziale operativa.

L'unico candidato classificato `credential-context` è in `tests/coordination/test_static_checks.py`: è una fixture sintetica assegnata alla variabile di test `credential`, usata per verificare che il triage riconosca correttamente un contesto credenziale.

**Esito della revisione:** nei contesti dei 71 finding non è stata identificata una credenziale operativa. Questa è una conclusione della revisione semantica del sorgente, non una garanzia di assenza di segreti. Il check `secret-scan` resta formalmente `failed` fino a una nuova esecuzione verificata.

## Correzione implementata nel branch dedicato

Il branch `fix/tab-secret-scan-context-triage-20261214` introduce correzioni circoscritte:

- riconoscimento strutturale di ref Git, link/file path e percorsi di artefatti con estensioni note;
- riconoscimento di espressioni di codice composte da identificatori/valori tipizzati, senza sopprimere assegnazioni credenziali letterali;
- riconoscimento del solo marker esplicito `synthetic-no-secret`, non di una categoria generica di stringhe; il marker deve corrispondere all'intero valore e una sottostringa non esenta il candidato;
- generazione runtime dei valori ad alta entropia nelle fixture, evitando di versionare valori sintetici lunghi nel sorgente;
- mantenimento del blocco per candidati ambigui e assegnazioni credenziali non riconosciute come fixture.

Non sono state introdotte allowlist per percorso, esclusioni globali, disattivazioni del secret scanner o modifiche al bundle installato su Termux.

## Verifiche

- **Test Termux confermati:** 51/51 superati eseguendo `tests.coordination.test_readonly_auditor` e `tests.coordination.test_static_checks` sulla HEAD `f2f488707b3648f4f10d90d9bdb77cc2fba3a975`; output riportato: `Ran 51 tests in 8.218s — OK`. La verifica precedente 50/50 sulla HEAD `8261c8c...` resta storica e superata da questo risultato.
- La verifica dei test non equivale a una nuova esecuzione del secret scan sull'intero repository.
- Il triage e l'audit read-only sulla nuova HEAD restano da eseguire; ogni finding residuo dovrà essere verificato singolarmente.
- Nessuna CI privata, installazione/attivazione su Termux, polling, esecuzione di codice PR o invocazione Goose è stata eseguita o autorizzata da questo documento.

## Audit read-only della PR #154 — 14 dicembre 2026, 21:57 UTC

L'audit one-shot è stato eseguito dall'installazione trusted R3.5.3 sulla HEAD `ff77321ed2f035c3b21c87be14c945fa88feb87e`, con base `ef010e789b4d1d15375c3834703389394f02ff8a`.

- Preflight: doctor 9/9 e self-test 5/5, entrambi `passed`.
- Inventario: 292 file, 55 directory, 2.593.076 byte; un gzip analizzato in memoria, zero binari saltati.
- Controlli superati: Git read-only, filesystem, inventory, diff-check, sintassi Python (108 file), JSON (24 file) e policy-paths.
- Secret scan: `failed`, con 67 finding non troncati: 66 `high-entropy-token` e un `credential-assignment`.
- Il report dichiara `execution=not-performed`, `goose=not-invoked`, `network=not-used`, `repository_mutations=none`; il verifier dichiara `github_mutations=none` e pubblicazione report disabilitata.

### Limite di interpretazione: scanner effettivamente usato

Il bundle trusted R3.5.3 installato pinna `coordination/worker/static_checks.py` al blob Git `5d6cb4ec9c44e3371e9954a8335339bb29ad3adc`. Sulla HEAD della PR #154, lo stesso file ha blob `9badc1100d60d4034c2d5d0cb9c0f22e4ccba385`. Pertanto l'audit non ha eseguito né valutato la nuova logica scanner proposta nella PR: ha riutilizzato la versione trusted precedente, come richiesto dal confine di fiducia.

La revisione statica dei percorsi e delle righe mostra numerosi candidati riconducibili a nomi di modelli/artefatti, riferimenti Git e documentali, parametri di codice e fixture. Questo è coerente con falsi positivi strutturali del vecchio scanner, ma non basta a classificare automaticamente tutti i 66 finding come innocui.

Il finding `credential-assignment` alla riga 535 di `tests/coordination/test_readonly_auditor.py` deriva invece da una fixture di regressione intenzionalmente costruita per verificare che una sottostringa del marker sintetico non sopprima il rilevamento. Non è una credenziale operativa, ma la fixture letterale fa scattare lo scanner sul sorgente del test stesso.

### Correzione della fixture individuata dopo l'audit

Nel commit `308e83a0617d63b9f97a14f496bbe9ce2721b193`, la fixture è stata modificata per comporre il valore a runtime da due frammenti, mantenendo invariato il caso logico testato senza versionare nel sorgente la stringa che attiva `credential-assignment`.

Questa correzione non è ancora verificata con test Termux sulla nuova HEAD. Non modifica il matcher credenziale né introduce eccezioni/allowlist. Il risultato dell'audit sulla HEAD precedente resta `findings`; non è stato ripetuto.

### Ulteriore hardening individuato nella review del matcher

La review della patch ha rilevato che il nuovo riconoscimento dei prefissi Git usava una ricerca non ancorata all'inizio del candidato. Un token ad alta entropia che contenesse casualmente una sottostringa come `fix/` avrebbe potuto essere classificato come ref Git e quindi escluso dal finding. La classificazione è stata ristretta ai candidati che iniziano effettivamente con un prefisso ref Git.

- `coordination/worker/static_checks.py`: regex ancorata a inizio candidato e uso di `match`.
- `tests/coordination/test_readonly_auditor.py`: regressione con candidato sintetico che contiene `fix/` soltanto al suo interno; il candidato deve restare un finding high-entropy.
- Commit della correzione scanner: `0cafeb6d0c62f6518fdcfe47ffb01490ee3b2313`.
- Commit del test: `a86bdd40ad32bd8f1a33cd8f10627849446cf9c3`.

La regressione è stata aggiunta ma non ancora eseguita su Termux. Questa correzione riduce un rischio di falso negativo e non può essere considerata verificata finché il test non passa.

## Prossimo gate

1. **Completato:** i due moduli mirati sono stati eseguiti su Termux sulla HEAD `f2f488707b3648f4f10d90d9bdb77cc2fba3a975`: 51 test, tutti superati (`Ran 51 tests in 8.218s — OK`). È una verifica locale mirata, non una CI né un audit completo.
2. **Prossimo gate:** revisionare e preparare una nuova versione del bundle auditor trusted con pin esatti aggiornati. Il bundle deve includere soltanto la chiusura di dipendenze necessaria, passare i gate di manifest/hash e mantenere il profilo audit-only senza publisher, polling o Goose. La preparazione non implica installazione o attivazione.
3. Solo dopo una separata autorizzazione e installazione del nuovo bundle, eseguire un nuovo audit read-only one-shot della PR #154. Non riutilizzare il risultato R3.5.3 come verifica della nuova logica scanner.

Nessuna CI privata, publisher, Goose, installazione o attivazione del nuovo bundle è stata eseguita da questa tranche. I soli test eseguiti sulla HEAD corrente sono i 51 test mirati sopra indicati. La label `tab:ready` è già presente per l'audit precedente; non serve riaggiungerla.
