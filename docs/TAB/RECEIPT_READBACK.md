# TAB — read-back GET-only della receipt v1

**Stato: IMPLEMENTATO NELLA PR #232; test mock/offline; stato CI live tracciato sulla PR; METADATA-ONLY, NON DISPATCHABLE.**
**Operation ID:** tab.pr.reconcile_receipt.v1.

## Scopo e perimetro

coordination/worker/pr_cluster_receipt_readback.py implementa un adapter separato per verificare se una receipt v1 è presente nei commenti di una singola PR selezionata localmente. Riutilizza gli helper puri di pr_cluster_receipt_transport.py per selezionare il marker, validare l'envelope, applicare JSON Schema Draft 2020-12 e correlare request e receipt.

Il client GitHubReceiptReadbackClient è anonimo: non accetta né carica token e non invia header Authorization. La sola richiesta consentita è una GET HTTPS a:

/repos/{owner}/{repo}/issues/{number}/comments

Owner, repository, numero PR, request e validator sono parametri locali espliciti. Il repository e il numero PR della request vengono confrontati con la selezione locale prima della rete. Nessun URL, path, metodo o endpoint arriva dai commenti GitHub.

Lo stesso adapter GET-only è riutilizzato dal consumer separato `publish_receipt_only()` per il controllo iniziale, il recheck post-claim e la riconciliazione dopo il POST. Il riuso non aggiunge alcuna capacità mutativa a questo modulo.

## Budget e paginazione

- Timeout locale: 10 secondi per richiesta, configurabile solo localmente entro 1–30 secondi.
- Massimo 5 pagine, 100 commenti per pagina.
- Ogni risposta è letta fino a 1 MiB + 1 byte per rilevare il superamento; il budget complessivo è 5 MiB.
- La richiesta ordina i commenti per creazione decrescente e usa per_page=100.
- Si segue esclusivamente Link: rel="next". Il target deve essere un URL assoluto HTTPS su api.github.com, con path esatto della stessa repository/PR, query allowlistata e pagina immediatamente successiva.
- Redirect, host/path diversi, query duplicate o inattese, paginazione non sequenziale, JSON/shape malformati, commenti non testuali, timeout ed errori HTTP bloccano la riconciliazione.
- Se alla quinta pagina esiste ancora rel="next", il risultato è incomplete, anche se un marker valido è già stato visto. Non si dichiara unicità senza scansione completa.
- La paginazione GitHub non è uno snapshot atomico: commenti creati o cancellati durante la scansione possono spostare i confini tra pagine. Gli stati descrivono ciò che è stato osservato nelle risposte bounded, non una garanzia transazionale contro modifiche concorrenti.

## Stati restituiti

| Stato | Significato |
|---|---|
| found | Scansione completa; un solo marker osservato; envelope, schema e correlazione validi. |
| missing | Scansione completa; nessun marker osservato per il request ID selezionato. |
| conflict | Marker duplicati oppure unico candidato malformato/non correlato. |
| incomplete | Il limite di pagine è stato raggiunto mentre esiste una pagina successiva. |
| blocked | Selezione, trasporto, paginazione o risposta non superano i controlli fail-closed. |

La receipt viene restituita solo in stato found. Il risultato dichiara sempre provenance=self-reported: un commento GitHub non autentica il dispositivo, non dimostra l'esecuzione locale e non costituisce attestazione crittografica.

## Confini di sicurezza

- Solo GET anonimo; nessun header Authorization, token READ o PUBLISHER.
- Questo modulo non esegue POST, PATCH, DELETE, label operation o retry. Il POST è confinato al client separato `pr_cluster_receipt_publisher.py`.
- Nessuna modifica a `pr_report_publisher.py` o al publisher legacy; il consumer receipt-only separato usa questo adapter senza accorparne le capacità.
- L'adapter non implementa grant, claim, lock, consumer, dispatcher, polling, scheduler o auto-dispatch; il consumer publisher locale lo invoca come helper GET-only sotto il proprio lease/grant.
- Nessuna persistenza locale, Git, filesystem, workspace, Goose o esecuzione di codice PR.
- Il catalogo registra l'operation ID soltanto come metadata_only, con dispatch_enabled=False. Il modulo non è collegato a un dispatcher.

Questo adapter non decide D-2 (uso live dello scope repo-wide PUBLISHER) né D-6 (uso della label `tab:ready`). Il consumer publisher separato è implementato con grant autonomo e policy default-disabled; il read-back resta GET-only e non abilita da solo la pubblicazione o l'esecuzione del cluster.

## Riconciliazione locale append-only

`coordination.worker.pr_cluster_reconcile_cli` è un wrapper foreground locale separato. Accetta soltanto il run UUID già presente nel ledger; repository, PR e pin sono letti dall'identità locale del run. Non accetta URL, token, endpoint o parametri GitHub remoti.

Sono disponibili due modalità esplicitamente distinte:

```sh
# Verifica GET-only: usa solo il lock condiviso esistente, senza scritture
python -m coordination.worker.pr_cluster_reconcile_cli --run-id UUID --check-only

# Registrazione append-only: percorso separato, con mutazione locale esplicita
python -m coordination.worker.pr_cluster_reconcile_cli --run-id UUID --record
```

Entrambe validano il formato UUID canonico lowercase prima di accedere al ledger. `--check-only` usa il modulo `pr_cluster_readonly_ledger.py`: controlla proprietario, tipo e permessi di HOME, directory, database e lock esistente; apre il lock TAB esistente in sola lettura e acquisisce un flock condiviso non bloccante, senza creare o modificare il file. Apre poi SQLite con URI `mode=ro&immutable=1` e `PRAGMA query_only=ON`; accetta soltanto schemi v2/v3 e un run publisher `IN_DOUBT`, stage `IN_DOUBT`, grant `consumed`, con digest dello stage e identità repository/PR/pin validi. Non crea directory o lock, non inizializza `RunGrantLedger`, non migra lo schema, non invoca recovery e non registra evidenza. Se esiste un WAL non vuoto o un rollback journal, si arresta senza aprire il database: `immutable=1` ignora i frame WAL e la lettura del solo file principale non sarebbe coerente. Un WAL esistente di zero byte è ammesso perché non contiene frame; il reader ne verifica identità, dimensione e timestamp prima e dopo la lettura, sotto lock condiviso. Un eventuale SHM preesistente non viene aperto né modificato da SQLite in modalità immutable e resta invariato. Ogni variazione del WAL durante il controllo blocca l'esito. Il lock coordina i writer TAB conformi allo stesso protocollo; non protegge da processi esterni che lo ignorano. Il lock coordina i writer TAB conformi allo stesso protocollo; non protegge da processi esterni che lo ignorano. Dopo la lettura esegue soltanto il GET anonimo bounded e restituisce lo stato osservato. Il percorso restituisce un esito di verifica, non una receipt attestata e non modifica il run.

`--record` resta separato: acquisisce il lock HOME e inizializza il ledger, quindi può migrare v2→v3 preservando grant, run e stage. Non invoca `recover_abandoned_runs()`; registra soltanto l'evidenza del run terminale sotto una lease attiva. Le migrazioni da schemi legacy più vecchi mantengono le proprie regole e non vanno confuse con questa migrazione. Ricostruisce un selettore di readback dai pin locali: non è il documento originale e non consente di verificare il digest originale della request. Esegue esclusivamente la scansione anonima GET già descritta.

Solo con stato `found`, schema valido, marker unico nella scansione completa e identità completa corrispondente, il ledger registra una riga append-only nella tabella `receipt_reconciliations` (schema v3). La tabella ha trigger che rifiutano UPDATE e DELETE. La registrazione conserva digest della receipt, digest dello stage originale, pin, conteggi GET, sessione/boot e `request_digest_verified=0`. La riga è idempotente per coppia run/receipt ID: lo stesso receipt ID non viene duplicato, mentre receipt ID distinti possono produrre evidenze append-only separate per lo stesso run. Ogni riga conserva la propria osservazione; non viene scelta o promossa automaticamente una receipt come esito del publisher.

La riconciliazione **non** cambia stato di run, stage o grant: restano rispettivamente `in_doubt`, `in_doubt`, `consumed`. Non trasforma un POST ambiguo in un successo del publisher e non fornisce attestazione crittografica. `--record` è una scelta locale esplicita; le due modalità sono mutuamente esclusive e una delle due è obbligatoria. La modalità `--check-only` non scrive nel ledger; `--record` può inizializzarlo/migrarlo e aggiunge evidenza append-only. Nessuna delle due esegue mutazioni GitHub, retry, polling o dispatch.

## Verifica

I test in tests/coordination/test_pr_cluster_receipt_readback.py usano client e opener fittizi: non effettuano rete reale e non richiedono credenziali. Coprono found/missing/conflict/incomplete/blocked, marker duplicati e non validi, paginazione, limiti, URL ostili, redirect, errori HTTP, timeout, response size e assenza di Authorization. La CI Linux verifica la suite offline; non è una prova Termux o un test contro l'API GitHub live.
