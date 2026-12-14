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

- **Test Termux confermati:** 50/50 superati eseguendo `tests.coordination.test_readonly_auditor` e `tests.coordination.test_static_checks` sulla HEAD `8261c8c4f50ff5330e73292aec3cd2d0582b7265`; output riportato: `Ran 50 tests in 11.590s — OK`.
- La verifica dei test non equivale a una nuova esecuzione del secret scan sull'intero repository.
- Il triage e l'audit read-only sulla nuova HEAD restano da eseguire; ogni finding residuo dovrà essere verificato singolarmente.
- Nessuna CI privata, installazione/attivazione su Termux, polling, esecuzione di codice PR o invocazione Goose è stata eseguita o autorizzata da questo documento.

## Prossimo gate

Serve autorizzazione esplicita per aggiungere la label `tab:ready` alla PR #154 e lanciare un singolo audit read-only con l'auditor trusted. L'audit non deve eseguire codice della PR, test/build, Goose o publisher. Il risultato del secret scan va letto e valutato prima di dichiarare l'audit clean.
