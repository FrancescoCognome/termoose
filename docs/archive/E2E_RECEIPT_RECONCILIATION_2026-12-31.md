# Evidenza operativa — ciclo receipt PR #370

**Aggiornamento:** 31 dicembre 2026  
**Esecuzione originaria:** 30 dicembre 2026  
**Repository:** `FrancescoCognome/termoose`  
**Stato:** GET live e riconciliazione locale verificati su Termux; capability automatica NON ATTIVA.

## Ambito

Questa scheda registra il risultato osservato del primo ciclo V1-A/V1-B GitHub–Termux–GitHub sulla PR [#370](https://github.com/FrancescoCognome/termoose/pull/370), eseguito il 30 dicembre e riconciliato localmente il 31 dicembre. La receipt è stata pubblicata con un singolo POST nell'esecuzione originaria ed è visibile nel [commento receipt #8220228878](https://github.com/FrancescoCognome/termoose/pull/370#issuecomment-8220228878). Durante la riconciliazione descritta qui non è stato ripetuto il POST. I pin contenuti nella receipt sono base `b678a7cd22e458685f9b3fe9ddb1cfdd89d827b7` e head `2d598a0507ce3b4c980da593fc458293e70aa4cf`.

Il codice locale di riconciliazione è stato integrato tramite [PR #372](https://github.com/FrancescoCognome/termoose/pull/372), merge commit `e983045389011c291047ad9350a889b22459db00`. Il checkout Termux è stato aggiornato a quel commit e la CLI è stata verificata presente e avviabile.

## Prove osservate

### 1. Controllo `--check-only`

Il comando ha restituito:

- `readback_status=found`;
- `receipt_id=13e1b3a5-4367-4190-862f-a5dd1ec0e92e`;
- 1 pagina e 4 commenti esaminati;
- 15.372 byte di risposta;
- lock `shared-read-only`;
- SQLite `ro+immutable=1`;
- nessuna mutazione GitHub e nessuna mutazione del ledger;
- nessuna lease acquisita e nessuna recovery di sessione.

La receipt è stata quindi ritrovata tramite GET anonimo indipendente, senza scritture locali.

### 2. Controllo `--record`

Il comando ha eseguito un nuovo readback e ha restituito:

- `readback_status=found`;
- `reconciliation_record_present=true`;
- `already_recorded=true`;
- `new_record_appended=false`;
- `github_mutations=none`;
- `session_recovery_performed=false`.

Il ledger ha dunque confermato la presenza della registrazione append-only per quella receipt. **Questa invocazione non ha aggiunto una nuova riga**: il risultato non consente di inferire quando o da quale invocazione precedente la registrazione fosse stata inserita.

La registrazione conserva `provenance=self-reported` e `request_digest_verified=false`.

## Stato conservato

Il comando ha riportato:

| Elemento | Stato |
|---|---|
| Run | `in_doubt` |
| Stage | `in_doubt` |
| Grant | `consumed` |
| Receipt readback | `found` |
| Evidenza di riconciliazione | Presente |

Questi stati sono intenzionali. La receipt dimostra che GitHub conserva il risultato dichiarato e che il readback lo ha ritrovato; non costituisce attestazione crittografica del dispositivo né prova indipendente dell'esecuzione locale. Il run e lo stage non sono stati promossi a `completed`, e il grant non è stato riaperto.

## Esito dell'audit originario

L'esito scanner originario resta `findings` (11 finding `secret-scan`), non `clean`. Il triage contestuale eventualmente effettuato non riclassifica il risultato originale dello scanner.

## Cosa è dimostrato e cosa no

**Dimostrato in questo ciclo:**

- esecuzione manuale locale della CLI di riconciliazione su Termux;
- GET anonimo bounded con ritrovamento della receipt;
- registrazione append-only già presente e riconosciuta come idempotente;
- nessun nuovo POST, nessuna mutazione GitHub e nessuna recovery globale durante la riconciliazione;
- preservazione degli stati `IN_DOUBT` e del grant `consumed`.

**Non dimostrato o non attivato:**

- polling persistente o dispatch automatico;
- webhook che avviano esecuzioni;
- shell remota o esecuzione di codice fornito da PR;
- Goose o task execution remota;
- isolamento OS, contenimento egress, resilienza a crash/power-loss o recovery end-to-end;
- attestazione indipendente del dispositivo o verifica del digest della request originale.

Il ciclo è una prova circoscritta, supervisionata e manuale. Non modifica i gate TAB e non autorizza l'attivazione di capability automatiche.

## Riferimenti

- [PR #370 — revisione sottoposta al ciclo](https://github.com/FrancescoCognome/termoose/pull/370)
- [PR #372 — CLI GET-only e registrazione append-only](https://github.com/FrancescoCognome/termoose/pull/372)
- [Documentazione del protocollo di readback e riconciliazione](../TAB/RECEIPT_READBACK.md)
- [Runbook bridge](../TAB/BRIDGE.md)
