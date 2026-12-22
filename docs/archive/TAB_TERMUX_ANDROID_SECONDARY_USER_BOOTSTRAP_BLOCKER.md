# Blocco Termux su utente Android secondario

**Stato:** bloccante, verificato il 30 novembre 2026.  
**Decisione:** D-024, nella forma che colloca Termux/Goose nel profilo Android secondario ID 10, è sospesa e non è una base di deployment valida con il Termux ufficiale.

## Evidenza sul dispositivo

L'utente ha installato Termux da F-Droid nel profilo Android secondario (user ID 10), ma il bootstrap non può essere completato. Non procedere con retry ripetuti, copia del prefisso dal profilo principale, symlink, patch manuali o condivisione delle directory private tra profili.

## Evidenza upstream

Il comportamento è un limite noto del bootstrap ufficiale Termux multi-user:

- [termux/termux-app#2291 — non-primary user bootstrap functionality](https://github.com/termux/termux-app/issues/2291): il bootstrap usa un `$PREFIX` hard-coded e non supporta l'installazione in un utente non primario.
- [termux/termux-app#2765 — Multi-user support](https://github.com/termux/termux-app/issues/2765): issue di riferimento per il supporto multiutente.
- [termux/termux-app#4898](https://github.com/termux/termux-app/issues/4898): riproduce il messaggio «Termux can only be run as the primary user» in un profilo non-admin.
- [termux/termux-app#5002](https://github.com/termux/termux-app/issues/5002): report da Android Second Space; il path assegnato al profilo è `/data/user/10/com.termux/files`, mentre il bootstrap richiede `/data/data/com.termux/files/usr`.
- Il codice upstream espone esplicitamente il messaggio e il controllo in [PackageUtils.java / stringhe bootstrap](https://github.com/termux/termux-app/blob/master/app/src/main/res/values/strings.xml).

La causa non è la provenienza F-Droid: installare lo stesso APK in un profilo secondario non risolve la differenza di path e il controllo del primary user. La documentazione upstream avverte inoltre di non mischiare APK/plugin provenienti da firme diverse.

È stato segnalato un fork sperimentale di terze parti con bootstrap modificato ([AutoPie](https://github.com/cryptrr/AutoPie)); non è una build ufficiale Termux e i commenti upstream indicano limitazioni agli aggiornamenti dei pacchetti. Non è approvato come workaround per Termoose.

## Conseguenze per Termoose/TAB

- La PR V1-AA (#74) e il documento `TAB_GOOSE_SECONDARY_USER_EXECUTOR.md` descrivono un percorso che presuppone Termux avviabile nel profilo 10. Tale prerequisito è fallito sul dispositivo e il percorso non è deployabile con Termux ufficiale.
- Non attivare `allow_goose_execution`; non installare Goose in quel profilo; non tentare di aggirare il controllo del bootstrap.
- Non modificare o ricollocare Termux, Goose, Kai, modelli, servizi, credenziali o dati del profilo principale.
- Il profilo Android 10 può restare creato, ma non va considerato un executor TAB disponibile.
- TAB resta in modalità Git-only / non esecutiva: niente invocazione Goose da task remoti, niente polling operativo e niente pubblicazione automatica.

## Revisione architetturale richiesta

D-024 deve essere marcata come **bloccata/non realizzabile con Termux ufficiale nel profilo secondario**, non come approvazione operativa valida.

Le alternative devono essere rivalutate senza intervenire sul dispositivo:
1. mantenere Termux e Goose nel profilo principale e progettare un confine di esecuzione reale che non pretenda di isolare Goose tramite prompt/cwd/branch;
2. spostare l'esecutore in un ambiente separato supportato (ad esempio un host Linux/VM dedicato) e mantenere il telefono come supervisore Git-only;
3. valutare un fork Termux soltanto con audit indipendente di bootstrap, aggiornamenti, firma, manutenzione e sicurezza; non adottarlo per semplice compatibilità apparente.

Nessuna alternativa è selezionata da questo addendum. Prima di scegliere servono confronto dei requisiti, threat model, piano di migrazione/rollback e autorizzazione esplicita per qualsiasi modifica runtime.

## Stato dell'intervento

- Nessuna modifica al profilo principale.
- Nessun bootstrap completato nel profilo 10.
- Nessuna installazione Goose nel profilo 10.
- Nessun token o segreto configurato.
- Nessun task TAB eseguito da Goose.
- Nessun merge, deployment o modifica a `main`.

## Riferimenti

- [Termux app repository](https://github.com/termux/termux-app)
- [Termux issue #2291](https://github.com/termux/termux-app/issues/2291)
- [Termux issue #2765](https://github.com/termux/termux-app/issues/2765)
- [Termux issue #4898](https://github.com/termux/termux-app/issues/4898)
- [Termux issue #5002](https://github.com/termux/termux-app/issues/5002)
