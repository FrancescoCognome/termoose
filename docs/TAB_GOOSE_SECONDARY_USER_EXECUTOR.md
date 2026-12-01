# TAB — Goose executor su utente Android secondario

<badge>Bloccato: prerequisito runtime non supportato</badge>

**Stato:** il codice sperimentale dell’adapter è presente nella PR #74 ma viene mantenuto hard-disabled; nessun percorso TAB può invocare Goose. Il deployment su Android user 10 è inoltre bloccato.  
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

## 4. Stato del codice V1-AA — hard-disabled

La PR #74 conserva un prototipo sperimentale, ma questa tranche non abilita l'esecuzione:

- coordination/worker/goose_executor.py mantiene il codice sorgente dell'adapter, ma GOOSE_EXECUTION_ENABLED = False è un gate nel codice, non un'impostazione locale modificabile.
- preflight_goose() e execute_goose() falliscono prima di eseguire qualsiasi comando o creare un processo.
- execute_task_once() fallisce prima di leggere l'inbox, creare claim o invocare il preflight.
- LocalPolicy rifiuta allow_goose_execution: true; un task o un file policy non possono riabilitare il percorso.
- I test verificano che subprocess.run e subprocess.Popen non vengano chiamati e che il task non venga acquisito.

Il gate è intenzionalmente ridondante. Rimuoverlo richiede una modifica separata, review, superamento di TAB_GOOSE_SECURITY_GATE.md e autorizzazione esplicita del supervisore. La CI verifica soltanto che il percorso resti disabilitato; non dimostra isolamento OS e non costituisce un test di Goose.

La run #620 sulla precedente head 9ea9b2b4df64c5420f4b8cc28faebf5e05efd5c7 è fallita nel repository validator perché mancava nel manifest il documento sul bootstrap secondario; i test successivi erano stati saltati. La correzione del manifest e i test di hard-disable sono inclusi nella head 9ad0008b1a04aabfab5a7fd2661ca13e617c4602. GitHub Actions run #659 ha concluso success su questa SHA: repository validator, router 102/102 e TAB 140/140. La head finale PR #74 692b0f2b2d2c25d39ef450fc5f993d3a3121ea01 è stata poi validata dalle run #662 (push) e #663 (pull_request), entrambe success con gli stessi conteggi. Il risultato verifica il blocco del codice, non l'isolamento OS o il deployment Termux.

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



### CI head PR #74 aggiornata — 1 dicembre 2026

La head 966e3795a3c49fe7853bf4ad028b018a2af0363d è stata verificata dalle run #665 (push) e #666 (pull_request), entrambe success: repository validator, router 102/102 e TAB 140/140. Il risultato non cambia lo stato hard-disabled e non dimostra isolamento OS o fattibilità Termux.


La successiva head documentale 8b5093754bebfd158c1f678af0ef783e723d5f75 ha superato GitHub Actions run #668 (push): repository validator, router 102/102 e TAB 140/140. Nessuna invocazione Goose o prova Termux.
