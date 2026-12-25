# TAB — read-back GET-only della receipt v1

**Stato: IMPLEMENTATO NELLA PR #232; test mock/offline; stato CI live tracciato sulla PR; METADATA-ONLY, NON DISPATCHABLE.**
**Operation ID:** tab.pr.reconcile_receipt.v1.

## Scopo e perimetro

coordination/worker/pr_cluster_receipt_readback.py implementa un adapter separato per verificare se una receipt v1 è presente nei commenti di una singola PR selezionata localmente. Riutilizza gli helper puri di pr_cluster_receipt_transport.py per selezionare il marker, validare l'envelope, applicare JSON Schema Draft 2020-12 e correlare request e receipt.

Il client GitHubReceiptReadbackClient è anonimo: non accetta né carica token e non invia header Authorization. La sola richiesta consentita è una GET HTTPS a:

/repos/{owner}/{repo}/issues/{number}/comments

Owner, repository, numero PR, request e validator sono parametri locali espliciti. Il repository e il numero PR della request vengono confrontati con la selezione locale prima della rete. Nessun URL, path, metodo o endpoint arriva dai commenti GitHub.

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
- Nessun POST, PATCH, DELETE, label operation o retry.
- Nessuna modifica a pr_report_publisher.py o al publisher legacy.
- Nessun grant, claim, lock, dispatcher, consumer, polling, scheduler o auto-dispatch.
- Nessuna persistenza locale, Git, filesystem, workspace, Goose o esecuzione di codice PR.
- Il catalogo registra l'operation ID soltanto come metadata_only, con dispatch_enabled=False. Il modulo non è collegato a un dispatcher.

Questa tranche non decide D-2 (scope e permessi PUBLISHER), D-3 (grant durevole, clock, TTL e recovery) o D-6 (uso della label tab:ready). Non abilita la pubblicazione della receipt né l'esecuzione del cluster.

## Verifica

I test in tests/coordination/test_pr_cluster_receipt_readback.py usano client e opener fittizi: non effettuano rete reale e non richiedono credenziali. Coprono found/missing/conflict/incomplete/blocked, marker duplicati e non validi, paginazione, limiti, URL ostili, redirect, errori HTTP, timeout, response size e assenza di Authorization. La CI Linux verifica la suite offline; non è una prova Termux o un test contro l'API GitHub live.
