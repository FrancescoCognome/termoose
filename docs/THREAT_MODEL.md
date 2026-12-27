# Modello di rischio e contenimento degli errori

**Stato:** proposta di baseline per la revisione, 17 dicembre 2026. Non apre gate, non autorizza operazioni sul dispositivo e non modifica il comportamento runtime.

## 1. Obiettivo e perimetro

La priorità di sicurezza di Termoose è prevenire errori operativi e limitarne le conseguenze: operazioni non volute, parametri errati, target sbagliati, ripetizioni, stati parziali, perdita o pubblicazione accidentale di dati.

La resistenza a un attaccante determinato che abbia già ottenuto esecuzione con lo stesso UID dell'utente non è il requisito primario di questo modello. È un rischio residuo esplicito, non una proprietà dimostrata né una dichiarazione che gli attacchi siano impossibili. Restano necessari controlli basilari contro input remoti non attendibili, dipendenze compromesse e credenziali esposte: questi eventi possono causare danni anche senza un attacco mirato.

Il modello si applica al bridge GitHub–Termux e, progressivamente, alle capability locali di Termoose. Non certifica la sicurezza generale di Android, Termux, provider esterni o dipendenze.

## 2. Rischi prioritari

| ID | Rischio accidentale | Esempio | Controllo richiesto |
|---|---|---|---|
| E-01 | Operazione non voluta | Un task attiva una funzione diversa da quella intesa | Operation ID allowlisted e descrizione leggibile |
| E-02 | Target errato | Branch, repository, directory o dispositivo sbagliato | Identità e target espliciti, verifica prima dell'azione |
| E-03 | Parametri errati | Percorso, limite o identificatore fuori dominio | Schema tipizzato, range e allowlist |
| E-04 | Duplicazione | Retry dopo timeout o receipt non ricevuta | Idempotenza, chiave operazione e stato persistente |
| E-05 | Esito parziale/incerto | Crash dopo modifica ma prima del report | Fasi registrate, recovery manuale o deterministico; no retry cieco |
| E-06 | Perdita dati | Sovrascrittura o cancellazione | Dry-run, backup verificato, rollback quando possibile |
| E-07 | Effetto collaterale | Processo senza timeout o output illimitato | Timeout, limiti CPU/memoria/processi/output e stop |
| E-08 | Pubblicazione errata | Log, percorso locale o dato personale inviato a GitHub | Allowlist artefatti, redazione, minimizzazione e revisione |
| E-09 | Credenziali esposte | Token ereditato da un processo figlio o incluso in un report | Credenziali separate, scope minimo, ambiente figlio pulito |
| E-10 | Stato documentale falso | Un test configurato è descritto come eseguito | Evidenze legate a commit, ambiente, comando ed esito |

## 3. Classi di operazione

### Classe R — lettura e verifica

Esempi: status, inventory limitato, validazione schema, lettura di metadati e audit read-only.

- Preferire output strutturato e minimizzato.
- Limitare directory, numero di risultati e dimensione.
- Nessuna scrittura o pubblicazione implicita.
- L'automazione resta subordinata al gate del trasporto e all'autorizzazione applicabile.

### Classe M — modifiche reversibili e circoscritte

Esempi: generare un file in una directory di lavoro dedicata, aggiornare un artefatto temporaneo o eseguire un test autorizzato.

- Mostrare prima il piano/diff quando possibile.
- Verificare target e precondizioni.
- Creare backup o snapshot prima della modifica rilevante.
- Registrare risultato e percorso di rollback.
- Richiedere autorizzazione esplicita per l'operazione e il suo ambito.

### Classe D — operazioni distruttive o con effetti esterni

Esempi: cancellazione, sovrascrittura non recuperabile, modifica di configurazioni runtime, deployment, invio di comunicazioni o pubblicazione di dati.

- Conferma esplicita immediatamente prima dell'azione.
- Anteprima dell'effetto, target e quantità coinvolta.
- Backup verificato o spiegazione del perché non è possibile.
- Procedura di rollback e verifica successiva.
- Nessuna esecuzione in batch senza un'autorizzazione che specifichi il batch.

Le classi descrivono il rischio dell'effetto, non concedono permessi. La policy locale resta l'autorità.

## 4. Controlli trasversali obbligatori

1. **Intento dichiarativo:** richieste remote con soli operation ID ammessi e parametri tipizzati; mai shell, argv, script inline o percorsi liberi.
2. **Policy locale:** allowlist e capability fidate, separate dal task e non modificabili dal task stesso.
3. **Preflight:** identità, repository, branch, SHA, target, parametri, precondizioni e spazio disponibile verificati prima dell'azione.
4. **Dry-run:** mostrare le modifiche previste per tutte le operazioni mutative supportate.
5. **Autorizzazione graduata:** nessuna autorizzazione dedotta da PR, commento, label o testo del task.
6. **Idempotenza e recovery:** identificatore stabile; registrazione dell'intento prima dell'effetto; stato incerto bloccato fino a riconciliazione.
7. **Contenimento:** timeout, limiti di risorse, output cap, cancellazione e gestione dei processi orfani.
8. **Dati e segreti:** minimizzazione, redazione, allowlist di pubblicazione e credenziali separate/non ereditate.
9. **Verifica:** controlli post-operazione e report che distinguano richiesto, avviato, completato e verificato.
10. **Tracciabilità:** log append-only per quanto possibile, con timestamp, identità dell'operazione, target, versione della policy, esito e riferimenti SHA; mai segreti o dati non necessari.

## 5. Rischio intenzionale e limiti accettati

Il modello non pretende di impedire a codice ostile già eseguito con i privilegi dell'utente di leggere o modificare le risorse accessibili a quell'UID. PRoot, worktree, Python isolated mode, ambienti ridotti e limiti applicativi non sono sandbox OS.

Per ridurre il rischio accidentale non è necessario introdurre una VM per ogni operazione. Un ambiente PRoot può essere usato come separazione operativa e per ripristinare dipendenze, senza attribuirgli garanzie di isolamento ostile.

Rimangono fuori dal perimetro ordinario e richiedono una decisione separata: esecuzione arbitraria di codice PR, shell remota, Goose, deployment, modifica del sistema Android e accesso indiscriminato a dati personali. Input e dipendenze esterni continuano a essere trattati come non attendibili.

## 6. Gate runtime invariati

Questo aggiornamento del threat model **non** abilita polling, webhook, scheduler, dispatch generale, esecuzione automatica di codice PR, Goose o modifiche al dispositivo.

I gate locali esistenti restano autorevoli. Finché isolamento OS ed egress non sono verificati e autorizzati, il lavoro prosegue con sviluppo Git-only, test mock/sintetici e verifiche read-only consentite. L'eventuale accettazione del rischio same-UID per un'operazione specifica deve essere esplicita, informata e circoscritta; non deriva dalla presente classificazione.

## 7. Criteri di accettazione

Il modello è adottabile quando:

- ogni operation ID ha classe di rischio, schema, target, precondizioni ed effetti documentati;
- ogni operazione mutativa ha dry-run o anteprima equivalente;
- operazioni distruttive hanno conferma, backup e rollback verificabile, oppure sono disabilitate;
- retry e crash non producono duplicazioni o ripetizioni cieche;
- timeout, output cap e stop sono coperti da test;
- i test dimostrano che task e report non possono introdurre comandi o percorsi arbitrari;
- le receipt distinguono esito dell'operazione e successo della pubblicazione;
- la documentazione dichiara sempre cosa è stato progettato, implementato, testato e verificato su Termux.

## 8. Evoluzione verso l'indipendenza da GitHub

GitHub è inizialmente trasporto e registro, non il motore interno di Termoose. L'architettura dovrà permettere di sostituirlo con una coda e un registro locali senza cambiare le capability:

1. separare il contratto del task dal trasporto GitHub;
2. introdurre uno store locale persistente per task, autorizzazioni, stati e receipt;
3. rendere dispatcher e policy indipendenti dal provider di trasporto;
4. verificare funzionamento offline, crash recovery e sincronizzazione successiva;
5. mantenere GitHub come connettore opzionale per revisione, backup e collaborazione.

La disconnessione è accettabile soltanto quando le funzioni essenziali continuano a operare offline e la riconnessione non perde, duplica o amplia autorizzazioni.

## 9. Proporzionalità e scelta del controllo di rete — 24 dicembre 2026

Ogni misura di hardening deve essere valutata rispetto a un rischio concreto, al beneficio operativo e al costo in complessità/manutenzione. La priorità è prevenire errori umani: target errati, operazioni non volute, duplicazioni, cancellazioni accidentali, pubblicazioni indesiderate e perdita di dati. Preferire controlli semplici e verificabili; evitare difese ridondanti o isolamento aggiuntivo senza un vantaggio proporzionato. Questo criterio non rimuove i limiti essenziali contro shell remota arbitraria, esecuzione automatica di codice PR e attivazione accidentale di Goose.

Per la rete Android, il proprietario ha scelto RethinkDNS always-on e il relativo firewall per-app come controllo di riferimento. Il lockdown di sistema Android (“Blocca connessioni senza VPN”) resta deliberatamente disattivato per evitare incompatibilità con proxy e applicazioni escluse. È un compromesso operativo esplicito, non un'equivalenza tecnica: se RethinkDNS viene arrestato, si interrompe o viene aggirato, il solo firewall interno non garantisce il blocco di tutto il traffico. Questo rischio residuo va documentato, senza riproporre il lockdown di sistema come requisito; le restrizioni applicative del bridge restano comunque necessarie.

## Provenienza e aggiornamento

Questo documento formalizza la priorità indicata dall'utente il 17 dicembre 2026: mitigare soprattutto i guai causati per errore, senza trattare la difesa da un attaccante determinato come requisito primario. Non sostituisce le decisioni operative TAB né prova che i controlli descritti siano già implementati.
