# Checkpoint clone cache TAB e riferimenti alla revisione GLM — 2026-12-17

## Scopo

Registrare le ultime operazioni confermate dall'utente sul clone cache del TAB Read-Only Auditor e rendere rintracciabile la discussione tecnica con GLM relativa alla catena PR #163 → #166 → #168.

## Clone cache Termux

Percorso locale:

`$HOME/.cache/termoose-auditor-r3.1-source/git`

### Stato confermato dall'ultimo output

- Checkout detached su `6b9979381d39c89e597b767893f9f033dd3450eb` (`chore(tab): retain pinned auditor source tree`), source commit indicato dal manifest del bundle R3.5.4.
- Il checkout ha scaricato 5 oggetti Git dalla rete. Non è quindi corretto descrivere questo passaggio come esclusivamente locale/no-network.
- Git ha segnalato 9 commit non più raggiungibili da branch dopo lo spostamento di HEAD.
- Per conservare la catena PR #168, l'utente ha creato il branch locale:
  - nome: `preserve/pr168-f40dd6d`
  - commit: `f40dd6dff706d9a955b35725f4b76f012299b0ce`
- L'output di verifica mostra il riferimento `refs/heads/preserve/pr168-f40dd6d` puntato esattamente a `f40dd6dff706d9a955b35725f4b76f012299b0ce`.
- HEAD è rimasto detached su `6b9979381d39c89e597b767893f9f033dd3450eb`.

### Interpretazione e limiti

Il branch `preserve/pr168-f40dd6d` conserva localmente il commit della PR #168 e la relativa storia raggiungibile. Non è un branch GitHub e non risulta pubblicato con push.

Il checkout a `6b997938...` serve a posizionare il clone cache sulla revisione sorgente dichiarata dal bundle R3.5.4. Non va confuso con la revisione del codice verifier/queue nella catena PR #163 → #166 → #168.

Queste operazioni non dimostrano che il verifier sia stato eseguito o che M1 sia superata. In questa sequenza non sono stati eseguiti verifier, doctor, self-test, dry-run, controlli dei token o operazioni di pubblicazione. Polling, dispatch, Goose e automazione restano disabilitati.

## Dove si trova la discussione con GLM

La discussione tecnica di riferimento è raccolta nella conversazione della **PR #163**:

https://github.com/FrancescoCognome/termoose/pull/163

Riferimenti diretti ai commenti principali:

1. Revisione indipendente dei due audit e aggiornamento della roadmap TAB:
   https://github.com/FrancescoCognome/termoose/pull/163#issuecomment-7784722190
2. Sintesi tecnica della seconda revisione GLM e sequenziamento M1 prima di M2:
   https://github.com/FrancescoCognome/termoose/pull/163#issuecomment-7785473106
3. Riscontro operativo alla seconda revisione GLM:
   https://github.com/FrancescoCognome/termoose/pull/163#issuecomment-7785546765
4. Aggiornamento successivo sulle verifiche CI di #168/#169 e sullo stato locale:
   https://github.com/FrancescoCognome/termoose/pull/163#issuecomment-7787348856

**Precisazione sulla provenienza:** nella timeline GitHub consultata, questi commenti risultano pubblicati dall'account `FrancescoCognome`, non da un account GitHub GLM. Sono note e riscontri inseriti nella PR che riportano e discutono la revisione GLM. Il repository consente quindi di ritrovare la discussione tecnica e i suoi riferimenti, ma non prova che la conversazione originale svolta nell'interfaccia GLM sia ospitata su GitHub. Per quella conversazione originale serve il relativo link o archivio della piattaforma GLM.

## Sequenza e decisioni da preservare

- M1 resta il gate prioritario: verificare manualmente e in modalità one-shot il verifier read-only sulla PR #167, con SHA esatti, ancestry dimostrata e report/exit code coerenti.
- La correzione #168 va mantenuta con il controllo ancestry; i test Linux disponibili tramite la PR temporanea #169 sono evidenza sul contenuto applicativo, ma non equivalgono a una run CI direttamente sulla ref #168.
- M2 (operation ID, parametri tipizzati e receipt) viene dopo il completamento dimostrato di M1.
- Nessun polling, webhook, scheduler, dispatch persistente, esecuzione di codice PR o invocazione Goose finché i gate di sicurezza e isolamento OS/egress non sono verificati e autorizzati.
- Nessun merge, push del branch locale di conservazione o modifica sul dispositivo è implicato da questa registrazione.

## Stato della registrazione

- Stato: **CONFERMATO** per i dati riportati nell'output Termux fornito dall'utente.
- Tipo: checkpoint documentale; non è un test funzionale né una verifica indipendente del dispositivo.
- Repository: `FrancescoCognome/termoose`.
- Branch di documentazione: `docs/tab-local-clone-checkpoint-2026-12-17`.
