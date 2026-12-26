# Trasporto GitHub della receipt TAB PR-cluster v1

**Stato:** helper puro di trasporto integrato nella PR #230; adapter read-back GET-only anonimo bounded integrato nella PR #232. Gli helper restano separati dal publisher POST-only introdotto in seguito; nessuno di questi moduli abilita dispatch. CI e stato live sono tracciati nelle PR dedicate.  
**Contratto:** tab-pr-cluster-request-v1 e tab-pr-cluster-receipt-v1.  
**Ambito:** serializzazione, selezione e parsing di un commento; nessuna API GitHub.

## 1. Envelope canonico

Il commento contiene esattamente due parti, senza testo libero prima o dopo:

~~~~text
<!-- termoose-tab-receipt-v1 request=<uuid-canonico> -->
~~~json
<una sola riga JSON canonica>
~~~
~~~~

Il marker contiene il request_id in forma UUID canonica minuscola e deve coincidere sia con request.request_id sia con receipt.request_id. Il marker serve soltanto a selezionare un commento durante il read-back: non autentica l'autore, non dimostra l'origine sul dispositivo e non attesta che un'operazione sia stata eseguita.

## 2. Serializzazione JSON

Il payload è prodotto con json.dumps usando ensure_ascii=False, sort_keys=True, separators=(",", ":") e allow_nan=False.

Il risultato è UTF-8, senza BOM, con chiavi ordinate, separatori compatti e nessun NaN/Infinity. Il parser rifiuta chiavi duplicate, root non-object, JSON malformato e qualsiasi payload che non coincida byte-per-byte con la forma canonica ricalcolata.

Il limite è **16.384 byte UTF-8 sull'intero commento**, marker e delimitatori inclusi. Non è un limite di caratteri.

## 3. Validazione e correlazione

Il chiamante costruisce i validator per entrambi gli schemi con JSON Schema Draft 2020-12 e FormatChecker, poi li passa agli helper. Per rendere effettivo il controllo RFC 3339 di date-time anche negli ambienti in cui jsonschema tratta i checker esterni come opzionali, l'ambiente di validazione installa esplicitamente rfc3339-validator. L'ordine obbligatorio è:

1. validare la request;
2. estrarre il marker e confrontarlo con request_id;
3. parsare il JSON rifiutando chiavi duplicate e costanti non standard;
4. verificare la forma canonica;
5. validare la receipt;
6. confrontare marker e receipt.request_id;
7. chiamare correlate_request_receipt() per identità repository/ID, PR, base/head SHA, membership degli operation ID e coerenza dello stato aggregato.

Gli helper sono in coordination/worker/pr_cluster_receipt_transport.py. serialize_receipt_comment() produce l'envelope solo dopo validazione e correlazione; parse_receipt_comment() restituisce la receipt validata o solleva ProtocolError. Le eccezioni di validazione sono normalizzate e non includono il payload.

## 4. Selezione per il read-back bounded

find_receipt_comment() riceve i body già raccolti dal chiamante e un request ID. Restituisce None se il marker esatto non compare, restituisce il body se compare una sola volta e solleva ProtocolError se compare più di una volta, anche nello stesso commento.

Il chiamante applica prima una finestra bounded. L'adapter GET-only in `pr_cluster_receipt_readback.py` limita la scansione a cinque pagine da 100 commenti, 1 MiB per risposta e 5 MiB complessivi; segue soltanto `Link: rel="next"` dopo aver validato host, path, query e pagina sequenziale. Il body selezionato passa integralmente a `parse_receipt_comment()`.

Un POST con esito ambiguo **non deve essere ripetuto**. Il read-back GET-only separato cerca il marker con GET bounded e classifica assenza, candidato unico o conflitto; non pubblica né ripete un POST ambiguo.

## 5. Confini e sicurezza

- Gli helper di questo modulo non usano publisher, GitHub, token, rete, Git, filesystem, lock, grant, dispatcher o label operation. Il client separato `pr_cluster_receipt_readback.py` esegue soltanto GET anonimi bounded; il publisher `pr_cluster_receipt_publisher.py` usa `serialize_receipt_comment()` ma mantiene un client POST-only distinto.
- Nessuna modifica a pr_report_publisher.py o al publisher legacy.
- Questo modulo non decide l'uso live del PAT PUBLISHER repo-wide `Issues: write` né il lifecycle label `tab:ready`; la capability publisher separata richiede grant autonomo e policy locale default-disabled.
- provenance=self-reported resta un'autodichiarazione, non una prova crittografica.
- Il formato non autorizza operazioni. Il catalogo registra quattro ID del cluster audit-only e il publisher receipt-only come quinta capability non-dispatchable; dequeue/requeue restano non registrati.

## 6. Verifica

I test in tests/coordination/test_pr_cluster_receipt_transport.py usano esempi sintetici, validator Draft 2020-12 e nessun accesso remoto. La CI della PR dedicata dovrà validare repository, documentazione, router e suite TAB offline sulla head esatta. Nessun test Termux o runtime GitHub è implicato.
