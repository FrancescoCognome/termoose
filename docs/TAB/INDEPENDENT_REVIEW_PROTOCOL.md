# Protocollo di revisione tecnica indipendente

**Ambito:** pull request del progetto Segretar IA, con particolare attenzione a TAB e al bridge GitHub–Termux.
**Stato:** procedura di revisione; non concede autorizzazioni operative e non sostituisce le policy del repository.

## 1. Obiettivo e indipendenza

La review deve individuare difetti concreti, regressioni, lacune di test e divergenze tra implementazione, documentazione e comportamento dichiarato. Il revisore non deve presumere che una funzionalità sia attiva perché documentata o che una CI verde dimostri la sicurezza del runtime.

Una review è indipendente quando il revisore:
- esamina direttamente il repository e la PR, senza basarsi soltanto su un rapporto precedente;
- identifica il commit esatto esaminato (head SHA) e il commit base;
- legge l'intero diff e segue il flusso dei componenti interessati, inclusi chiamanti, contratti, policy, test e documentazione;
- separa osservazioni verificate, inferenze e aspetti non verificati;
- non modifica il codice della PR durante la review.

Se questo protocollo o un documento canonico necessario non è disponibile, dichiarare il limite e applicare soltanto criteri espliciti e fonti effettivamente consultabili. Non inventare requisiti mancanti.

## 2. Verifica preliminare

Prima dell'analisi:
1. Verificare repository, numero PR, stato, base branch/SHA, head branch/SHA e autore.
2. Verificare che il diff corrisponda alla head dichiarata e che non sia cambiato durante la review.
3. Leggere il diff completo, inclusi file aggiunti, rimossi, rinominati e generati.
4. Consultare documenti canonici e decisioni applicabili; registrare eventuali conflitti o fonti mancanti.
5. Individuare i workflow CI associati esattamente alla head. Non attribuire alla head corrente risultati di commit precedenti.

Se la head cambia, fermare la valutazione corrente e ripetere i controlli sulla nuova head.

## 3. Criteri tecnici

Valutare, quando pertinenti:

- **Correttezza e regressioni:** comportamento precedente, compatibilità, casi limite, errori, timeout, input malformati e concorrenza.
- **Autorizzazioni:** privilegi minimi, confini tra policy e implementazione, grant locali, TTL, identità di sessione/boot, conferma esplicita e assenza di rinnovi o replay impliciti.
- **Mutazioni remote:** distinguere GET, POST, DELETE e altre mutazioni; verificare target e parametri pinned, idempotenza, readback e comportamento su esito ambiguo. Nessun retry automatico dopo una mutazione incerta.
- **TAB/bridge:** operazioni allowlistate, parametri tipizzati e validati, nessuna shell o esecuzione di codice arbitrario remoto, nessun dispatch/polling/Goose attivato per effetto collaterale.
- **Persistenza e recovery:** transazioni, lock, migrazioni, crash consistency, claim atomici, stati terminali, IN_DOUBT, recupero sessione e protezione da duplicazioni.
- **Integrità dei dati:** digest, provenienza, schema JSON, correlazione tra request/receipt, pin repository/PR/base/head, limiti di dimensione e sanitizzazione.
- **Audit e privacy:** minimizzazione dei dati, assenza di segreti e dati personali nei log/receipt, tracciabilità delle operazioni.
- **Documentazione e inventari:** coerenza con il comportamento reale, manifest, cataloghi, contratti e istruzioni operative.
- **Non regressione:** test esistenti e nuovi test devono coprire i comportamenti verificati. La sola aggiunta di test di sicurezza non sostituisce i test di regressione.

Per le modifiche a TAB, verificare esplicitamente che le nuove funzioni non allarghino le operazioni registrate, le capability del dispatcher o le autorizzazioni locali senza decisione esplicita.

## 4. Test e CI

Riportare soltanto test realmente eseguiti, con comando, ambito e risultato. Distinguere:
- test mirati dei moduli modificati;
- suite completa;
- controlli statici e validatori;
- CI Linux/offline;
- prove reali Termux/Android;
- test contro servizi remoti.

Un test non eseguito è NON VERIFICATO. Un fallimento in moduli non modificati può essere classificato come probabilmente ambientale soltanto se la causa è supportata da evidenze; non basta che i file non siano nel diff. Non descrivere la CI Linux come certificazione del dispositivo Android.

## 5. Classificazione dei rilievi

Ogni finding deve includere:
- ID stabile (F1, F2, ...);
- severità: Critical, High, Medium, Low o Informational;
- file e righe riferiti alla head esaminata;
- scenario riproducibile o condizione concreta;
- impatto e confine di sicurezza coinvolto;
- correzione minima consigliata;
- test che dimostri la correzione e protegga dalla regressione.

Non usare severità elevate per ipotesi prive di percorso concreto. Non declassare un difetto perché la CI è verde. Distinguere finding bloccanti da raccomandazioni non bloccanti.

## 6. Verdetto

Il rapporto deve esprimere un giudizio tecnico separato dallo stato formale GitHub:

- **GO:** nessun finding bloccante; restano eventuali rilievi non bloccanti e limiti dichiarati.
- **CONDITIONAL GO:** nessun blocco assoluto, ma condizioni verificabili devono essere soddisfatte prima del merge o dell'uso.
- **NO-GO:** almeno un finding bloccante o una verifica essenziale fallita/non disponibile.

Il verdetto tecnico non equivale a un'approvazione GitHub. Usare lo stato GitHub consentito dall'account; se il revisore è autore/proprietario della PR e GitHub non consente APPROVE o REQUEST_CHANGES, pubblicare una review COMMENTED e dichiarare esplicitamente il limite. Non presentare COMMENTED come APPROVED.

## 7. Pubblicazione e integrità del rapporto

Pubblicare il rapporto nella PR revisionata, preferibilmente come review formale con commento generale e commenti inline per finding specifici. Se non è possibile pubblicarlo, fornire il rapporto completo e spiegare il motivo.

Il rapporto deve contenere:
1. repository, PR, base SHA e head SHA;
2. verdetto tecnico e stato formale GitHub;
3. finding con severità, riferimenti e correzioni;
4. aree verificate senza finding;
5. test eseguiti e risultati CI esatti;
6. aspetti non verificati e limiti ambientali;
7. conferma del link alla review dopo un readback indipendente.

Non modificare codice, branch, issue, label, stato Draft o stato merge della PR durante la review. Non fare merge. Non pubblicare segreti, dati privati o informazioni runtime. Non dichiarare una review pubblicata senza averne verificato la presenza.

## 8. Divieti e limiti

Una review non concede grant TAB, non autorizza operazioni su Termux/dispositivi, non autorizza PAT o mutazioni GitHub ulteriori, non abilita polling, dispatch, webhook esecutivi, remote-code execution o Goose. Le autorizzazioni operative restano quelle definite dalle istruzioni di progetto, dalle policy locali e dalle approvazioni specifiche.

La review non deve correggere soglie, detector, findings o receipt per ottenere artificialmente un esito positivo. Le prove storiche vanno preservate e non sovrascritte.

## 9. Checklist finale

- [ ] Head e base SHA verificati e riportati.
- [ ] Diff completo e file pertinenti esaminati.
- [ ] Criteri e documenti canonici consultati; lacune dichiarate.
- [ ] Rischi, autorizzazioni, mutazioni e recovery valutati.
- [ ] Test mirati, regressioni, suite e CI distinti correttamente.
- [ ] Finding riproducibili, localizzati e classificati.
- [ ] Verdetto tecnico distinto dallo stato GitHub.
- [ ] Review pubblicata e presenza verificata, oppure impossibilità dichiarata.
- [ ] Nessuna modifica o operazione fuori dallo scope della review.
