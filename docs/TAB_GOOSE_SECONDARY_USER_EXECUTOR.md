# TAB — Goose executor su utente Android secondario

**Stato:** adapter implementato in una branch di revisione; nessuna installazione o esecuzione su Android.  
**Decisione:** D-024, approccio pragmatico basato sull'utente Android secondario dedicato, senza dichiarare una sandbox OS interna a Termux.

## 1. Decisione operativa

Il profilo Android secondario **termoose (user ID 10)** è il confine primario scelto per l'esecutore. Il profilo principale conserva Kai, i servizi Termux esistenti, i modelli e i dati personali. Nel profilo 10 si prevede di collocare soltanto Termux, Goose e il checkout TAB/Termoose necessario all'esecuzione.

Non introdurre FluxLinux, UserLAnd, Debian/PRoot o un container per questa architettura. Non spostare i servizi del profilo principale.

Il profilo 10 è stato creato e avviato dall'utente; la baseline disponibile indica che è ancora vuoto e che Termux non è installato lì. Questa documentazione non equivale a una verifica runtime aggiornata.

## 2. Confine di sicurezza effettivo

La separazione Android tra utenti è il confine esterno. All'interno del profilo 10, Goose e le sue estensioni operano con i permessi del processo Termux.

**Non è una sandbox per singolo task.** Goose può potenzialmente leggere e modificare tutti i file accessibili al proprio UID nel profilo 10, avviare processi figli e usare la rete disponibile. Il working directory, il prompt, il branch Git, i limiti applicativi e la modalità di approvazione Goose non impediscono tecnicamente l'accesso a percorsi esterni alla workspace.

Il rischio residuo è accettabile per il primo rollout soltanto mantenendo il profilo 10 dedicato e privo di dati personali e credenziali estranee ai task. Non usare questa modalità per task che richiedano:
- dati personali del profilo principale o storage condiviso;
- credenziali personali, sessioni o configurazioni di Kai;
- ADB, rish, Shevery, Dhizuku, root o gestione del dispositivo;
- accesso mutativo ai servizi del profilo principale;
- operazioni irreversibili o trasferimenti di dati sensibili.

La rete del profilo 10 resta disponibile: l'adapter non implementa un firewall o un filtro egress. Non dichiarare isolamento di rete.

**Credenziali:** qualunque API key o token GitHub conservato nel HOME del profilo 10 è leggibile da Goose e dai suoi processi figli, perché condividono lo stesso UID. Il prompt non protegge tali segreti. Non configurare credenziali con permessi di scrittura né abilitare la pubblicazione finché l'utente non abbia scelto consapevolmente questo rischio o non sia disponibile un publisher esterno/credential broker con separazione reale.

## 3. Preparazione richiesta prima dell'attivazione

Prima di abilitare la policy di esecuzione, l'operatore deve:
1. installare Termux nel profilo 10 e verificare che la shell appartenga davvero all'utente Android 10;
2. installare/verificare Goose nel profilo 10 senza modificare il Goose del profilo principale;
3. tenere HOME, configurazione, sessioni e credenziali Goose dentro lo storage privato di Termux del profilo 10;
4. non installare nel profilo 10 Shevery, ADB o strumenti che forniscano un canale verso il profilo principale;
5. non abilitare condivisione file/media tra profili per scambiare workspace o credenziali;
6. verificare con test read-only che checkout e workspace siano sotto HOME privato e che il profilo non contenga dati personali;
7. verificare versione e CLI Goose tramite `goose --version` e `goose run --help`.

L'installazione di app, la configurazione delle credenziali e il primo task reale richiedono un passaggio operativo separato e autorizzato. Nessuna di queste azioni è stata eseguita da questa PR.

## 4. Adapter V1-AA

Il nuovo `coordination/worker/goose_executor.py`:
- richiede un percorso assoluto del binario Goose dentro `PREFIX/bin`;
- verifica HOME privato e workspace user-owned sotto HOME;
- calcola l'Android user ID dall'UID multiutente e lo confronta con la policy locale;
- verifica la disponibilità della CLI e il supporto a istruzioni via stdin;
- invoca `goose run -i -` senza shell e senza TTY;
- usa un ambiente minimo con HOME/XDG config del profilo corrente;
- applica timeout, limite output, limite turni e terminazione del process group;
- restituisce soltanto versione, exit code, durata, byte e hash dell'output; non persiste il testo del modello.

La semantica CLI `goose run -i -` è documentata upstream per l'esecuzione one-shot da stdin. Il preflight verifica le opzioni effettivamente esposte dal binario installato prima dell'invocazione.

`coordination/worker/execution.py` collega intake → LocalPolicy → prepare/claim → controlli statici → Goose → controlli statici post-esecuzione. La pubblicazione è facoltativa, separata e richiede anche `allow_publication: true`; in caso contrario il task termina con stato `execution-checked` e non viene pubblicato. L'esito Goose e il risultato dei controlli post-esecuzione sono registrati nello stato locale: il publisher rifiuta esecuzioni fallite/incerte o controlli non superati, anche se viene invocato successivamente.

## 5. Policy locale indipendente

Nuovi campi ammessi nel file JSON locale, esterno al checkout:

```json
{
  "allow_goose_execution": false,
  "expected_android_user_id": 10,
  "max_goose_turns": 8
}
```

- `allow_goose_execution` è false per default e deve essere true per invocare Goose.
- `expected_android_user_id` è obbligatorio per l'esecuzione e deve corrispondere all'utente Android corrente.
- `max_goose_turns` è limitato a 1–50; timeout e output restano governati dai limiti già presenti nella policy.
- La pubblicazione continua a richiedere il grant distinto `allow_publication: true`, ma questo grant non protegge un token già leggibile da Goose nel medesimo HOME. La PR non implementa ancora un credential broker.
- Nessun campo può essere modificato dal task o dal repository remoto.

Comando one-shot:

```bash
python -m coordination.worker.orchestrator_cli \
  --repo "$HOME/termoose" \
  --policy "$HOME/.config/termoose/tab-policy.json" \
  execute TASK_ID --goose-bin "$PREFIX/bin/goose"
```

Per richiedere anche una PR draft, aggiungere `--publish`; il comando si ferma se la policy locale non abilita separatamente la pubblicazione. Non esiste polling, retry automatico, takeover di claim, merge o deployment.

## 6. Limiti e recovery

- Un timeout o output overflow termina il process group per quanto consentito dal sistema; non è una garanzia kernel contro processi che si stacchino o cambino sessione.
- Un errore o risultato incerto non deve essere ritentato automaticamente. Ispezionare workspace e stato locale prima di ogni recovery.
- I controlli post-esecuzione verificano integrità, scope, sintassi e secret patterns. Lo scanner segreti è euristico e non è una garanzia completa.
- Le istruzioni nel prompt sono mitigazioni, non enforcement.
- Il codice del task non deve ricevere credenziali o accesso ai dati del profilo principale.
- Nessun test su dispositivo, nessuna invocazione Goose reale e nessuna prova di isolamento cross-user sono dichiarati da questa PR.

## 7. Gate prima del primo task reale

- [ ] CI verde sulla head esatta della PR.
- [ ] Review del codice adapter e dei limiti subprocess.
- [ ] Termux e Goose installati nel profilo 10 con autorizzazione esplicita.
- [ ] Verifica read-only dell'UID Android 10, HOME, XDG config e path workspace.
- [ ] Conferma che il profilo 10 non contiene dati personali, credenziali di Kai, Shevery, ADB o rish.
- [ ] Task sintetico innocuo, senza accesso rete né modifiche fuori workspace.
- [ ] Verifica di timeout, output cap, process cleanup e controllo scope su dispositivo.
- [ ] Solo dopo, autorizzazione separata per il primo task reale.

## Riferimenti

- [TAB execution trust model](TAB_EXECUTION_TRUST_MODEL.md)
- [TAB integration readiness](TAB_INTEGRATION_READINESS.md)
- [TAB orchestrator V1-Z](TAB_ORCHESTRATOR_V1Z.md)
- [Goose CLI — running tasks](https://goose-docs.ai/docs/guides/running-tasks/)
