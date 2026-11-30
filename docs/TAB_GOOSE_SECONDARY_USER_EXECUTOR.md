# TAB — Goose executor su utente Android secondario

<badge>Bloccato: prerequisito runtime non supportato</badge>

**Stato:** adapter implementato e testato in CI, ma il percorso di deployment su Android user 10 è bloccato.  
**Decisione precedente D-024:** sospesa; non costituisce più un piano operativo valido con il Termux ufficiale.

## 1. Blocco confermato

L'utente ha installato Termux da F-Droid nel profilo Android secondario **termoose (user ID 10)**. Il bootstrap ufficiale non può essere completato.

È un limite noto del supporto multiutente di Termux, non un errore risolvibile cambiando sorgente APK: il bootstrap usa path hard-coded sotto `/data/data/com.termux/files/usr`, mentre Android assegna al profilo secondario un path come `/data/user/10/com.termux/files`; il controllo upstream impedisce l'avvio come utente non primario.

Riferimenti upstream:
- [termux/termux-app#2291 — non-primary user bootstrap functionality](https://github.com/termux/termux-app/issues/2291)
- [termux/termux-app#2765 — Multi-user support](https://github.com/termux/termux-app/issues/2765)
- [termux/termux-app#4898](https://github.com/termux/termux-app/issues/4898)
- [termux/termux-app#5002](https://github.com/termux/termux-app/issues/5002)
- [Messaggio e controllo bootstrap upstream](https://github.com/termux/termux-app/blob/master/app/src/main/res/values/strings.xml)

Dettagli e conseguenze: [TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md](TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md).

**Non tentare** retry ripetuti, copia del prefisso dal profilo principale, symlink, patch manuali o condivisione delle directory private tra profili. Non usare un fork non ufficiale come workaround senza audit e decisione separata.

## 2. Conseguenza per questa PR

La PR V1-AA (#74) implementa un adapter che richiede Android user ID 10, HOME privato e Goose disponibile in Termux. I test sintetici/CI verificano il comportamento del codice, ma non possono superare né validare il bootstrap Termux sul dispositivo.

Di conseguenza:
- l'adapter è **non deployabile** nel profilo 10 con Termux ufficiale;
- non installare Goose in quel profilo;
- non attivare `allow_goose_execution`;
- il profilo 10 non è un executor TAB disponibile;
- TAB resta Git-only/non esecutivo: niente Goose da task remoti, polling operativo o pubblicazione automatica.

## 3. Decisione architetturale da riaprire

D-024, che prevedeva Termux/Goose nel profilo secondario senza FluxLinux/PRoot/Debian, è sospesa perché il prerequisito Termux non è soddisfatto.

Alternative da valutare senza modificare il dispositivo:
1. mantenere Termux e Goose nel profilo principale e progettare un confine di esecuzione reale, senza trattare prompt/cwd/branch come sandbox;
2. spostare l'esecutore in un ambiente separato supportato (ad esempio host Linux/VM dedicato), lasciando il telefono come supervisore Git-only;
3. valutare un fork Termux soltanto dopo audit indipendente di bootstrap, aggiornamenti, firma, manutenzione e sicurezza.

Nessuna alternativa è selezionata da questo documento. Serve prima un confronto dei requisiti e del threat model. Qualsiasi modifica runtime richiede piano, rollback e autorizzazione esplicita separata.

## 4. Implementazione V1-AA (stato del codice, non deployment)

Il branch contiene:
- `coordination/worker/goose_executor.py`: preflight CLI, invocazione one-shot senza shell/TTY, ambiente ridotto, timeout, output cap e cleanup process-group best-effort;
- `coordination/worker/execution.py`: intake, LocalPolicy, prepare/claim, controlli pre/post esecuzione e gate pubblicazione;
- CLI `execute TASK_ID --goose-bin PATH`;
- policy locale con `allow_goose_execution: false` per default, `expected_android_user_id: 10` e limite turni;
- test sintetici per adapter, UID, policy, timeout, output cap e publisher gate.

Questa implementazione resta codice sperimentale/revisionabile, non autorizzazione all'esecuzione. La verifica CI non equivale a test su dispositivo.

## 5. Credenziali e sicurezza

Anche se un executor separato venisse reso disponibile, token/API key salvati nel HOME dello stesso UID Goose sarebbero leggibili da Goose e dai processi figli. La LocalPolicy separa il grant di pubblicazione ma non nasconde credenziali già accessibili al processo.

Non configurare token GitHub write né abilitare la pubblicazione finché non esiste un credential broker separato o l'utente non abbia accettato esplicitamente il rischio.

## 6. Stato operativo

- Nessun bootstrap completato nel profilo 10.
- Nessuna installazione Goose nel profilo 10.
- Nessuna modifica al profilo principale o ai suoi servizi.
- Nessun token o segreto configurato.
- Nessun task TAB eseguito da Goose.
- Nessun polling, merge, deployment o modifica a `main`.

