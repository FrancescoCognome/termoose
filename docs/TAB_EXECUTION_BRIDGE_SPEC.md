# TAB — specifica architetturale del bridge GitHub–Termux

**Stato:** proposta tecnica per revisione; non adottata, non implementata e non autorizzativa.  
**Data:** 17 dicembre 2026.  
**Ambito:** primo ciclo supervisionato GitHub → Termux → GitHub e sua evoluzione controllata.  
**Riferimenti prevalenti:** D-026/D-028, `docs/THREAT_MODEL.md`, `docs/ROADMAP.md`, `docs/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md`, `docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md`.

## 1. Decisione proposta in breve

Adottare un bridge **PR-driven, one-shot, locale-first e deterministico**. La Pull Request identifica il lavoro e il commit immutabile da esaminare; un piccolo manifest JSON versionato descrive soltanto l'intento; la policy e il registry installati localmente decidono se e come quell'intento può essere eseguito. GitHub non invia comandi. Termux non interpreta testo libero come istruzione operativa.

Il primo rilascio verificabile deve completare un round-trip **read-only**: individuare una PR autorizzata, verificare identità e SHA, recuperare il commit esatto, eseguire controlli trusted che trattano il contenuto PR come dati, produrre un report minimizzato e pubblicare una receipt riferita esattamente a quella revisione. Nessun test/build del codice PR è implicito in questa fase.

La progettazione distingue quattro piani:

1. **Control plane GitHub:** PR, commit, manifest, label e commenti di stato.
2. **Trust plane locale:** configurazione, registry operazioni, policy, pin del worker e credenziali.
3. **Execution plane Termux:** orchestratore one-shot, checkout isolato operativamente, runner trusted e capability limitate.
4. **Evidence plane:** journal locale, receipt, report, log privati e artefatti esplicitamente ammessi.

Il sistema deve restare utile anche senza Goose. Goose non è nel percorso critico e resta hard-disabled.

## 2. Obiettivi e non-obiettivi

### Obiettivi

- Evitare operazioni sbagliate, target errati, parametri fuori dominio, duplicazioni, stati parziali e pubblicazioni accidentali.
- Rendere ogni tentativo ricostruibile: repository, PR, base/head SHA, manifest digest, policy/registry version, operation ID, profilo, orari, esito e receipt.
- Ridurre le decisioni runtime: il worker applica un contratto già definito e si ferma su ambiguità.
- Consentire un primo ciclo senza eseguire codice PR.
- Introdurre in seguito test/build fissi soltanto come capability separate, con autorizzazione e gate distinti.
- Non dipendere dal formato legacy inbox/claim né da Goose per il primo alpha.
- Mantenere GitHub sostituibile in futuro tramite adapter, senza far dipendere il modello operativo dal provider.

### Non-obiettivi

- Difesa completa da malware intenzionale con esecuzione già ottenuta sotto lo stesso UID Termux.
- Sandbox OS, isolamento kernel o egress firewall forniti da PRoot, worktree o ambiente Python ridotto.
- Esecuzione di shell, argv, script inline, workflow o percorsi scelti dalla PR.
- Push del codice, merge, release, deployment, modifica runtime o gestione di dati personali.
- Polling continuo, daemon, avvio Android in background o scheduler nel primo rilascio.
- Exactly-once distribuito tra più dispositivi: GitHub Issues/PR commenti non forniscono una primitiva atomica di claim.
- Upload generico di file o log completi nel primo rilascio.

## 3. Principi invarianti

1. **La PR non è una concessione di permessi.** Label, body, manifest, commit e commenti sono input remoti non attendibili.
2. **La policy locale prevale sempre.** L'intersezione tra richiesta, registry locale e policy locale determina il massimo consentito; il task può solo restringere.
3. **L'identità è composta.** Repository ID/full name, PR number, base ref/SHA, head ref/SHA, manifest path/blob digest e versione del protocollo devono combaciare.
4. **Il commit è immutabile.** Non si esegue mai "l'ultima versione" risolta dinamicamente durante il lavoro: si usa lo SHA acquisito e poi verificato.
5. **Il dispatcher è trusted e locale.** Il task seleziona un operation ID noto; non sceglie eseguibili, comandi, argomenti CLI, working directory o environment.
6. **Nessun segreto nel processo di lavoro.** Il PAT non è ereditato dal runner, auditor, test o build.
7. **Fail closed.** Campo ignoto, schema non supportato, stato remoto ambiguo, drift, timeout o journal incoerente bloccano l'operazione.
8. **Nessun retry cieco.** Dopo un effetto iniziato e un esito incerto, la riconciliazione precede ogni nuovo tentativo.
9. **Il report descrive evidenze, non intenzioni.** Configurato, richiesto, avviato, terminato, verificato e pubblicato sono stati distinti.
10. **Le capability sono progressive.** Read-only, test/build, mutazioni locali e pubblicazione sono grant diversi.

## 4. Ruoli e responsabilità

| Parte | Responsabilità | Non può |
|---|---|---|
| Utente | Definisce obiettivo, confini e autorizzazioni che richiedono decisione umana | Delegare implicitamente autorizzazioni future |
| ChatGPT | Progetta, modifica branch/PR, definisce criteri, legge evidenze e decide il passo successivo | Dichiarare esecuzioni non provate o aprire gate da solo |
| GitHub | Conserva commit, PR, manifest, CI, report e tracciabilità | Essere considerato autorità della policy locale |
| TAB orchestrator | Coordina intake, preflight, esecuzione autorizzata, journal e report | Interpretare testo libero come comando |
| LocalPolicy | Definisce repository, operazioni, target, profili, limiti e grant | Essere modificata dal task |
| Operation registry | Associa ID stabili a handler trusted e parametri ammessi | Caricare handler dalla PR |
| Auditor/runner | Esegue esclusivamente procedure locali registrate | Ricevere PAT o permessi impliciti |
| Publisher | Pubblica solo report già validati e minimizzati | Pushare codice o inventare esiti |
| Goose | Eventuale adapter futuro | Essere richiesto dal primo ciclo o decidere policy |

## 5. Unità di lavoro: PR e manifest dichiarativo

La PR draft resta l'unità di lavoro umana. Per eliminare parsing ambiguo del body, si propone un file macchina a percorso fisso:

`.termoose/tab-request.v1.json`

Il worker legge quel solo percorso dal tree del commit head verificato. Il file è comunque input non attendibile: il JSON Schema controlla forma e tipi; il registry controlla gli ID; LocalPolicy applica i limiti effettivi. Il body PR rimane descrittivo per persone e non viene interpretato come protocollo.

### 5.1 Esempio di richiesta v1

```json
{
  "schema": "termoose.tab.request",
  "schema_version": 1,
  "request_id": "018f3d9a-7b6c-7a11-8c31-5df3c4a0b812",
  "intent": "verify",
  "operations": [
    {
      "operation_id": "tab.audit.repository",
      "operation_version": 1,
      "parameters": {
        "profile_id": "read-only-default"
      },
      "required": true
    }
  ],
  "acceptance": {
    "required_result": "passed",
    "allow_findings": false
  },
  "requested_limits": {
    "timeout_seconds": 180,
    "max_report_bytes": 32768
  }
}
```

Il manifest non include comandi, argv, URL, path, env, token, shell, binari, branch target o istruzioni testuali eseguibili. `request_id` è un UUID generato da ChatGPT e resta stabile per la stessa richiesta logica; il worker genera un distinto `run_id` per ogni tentativo ammesso.

### 5.2 Regole di validazione

- UTF-8, JSON object, dimensione massima iniziale 16 KiB, profondità massima 8, massimo 32 operazioni.
- Rifiutare chiavi duplicate, valori NaN/Infinity, numeri fuori range, stringhe oltre i limiti e proprietà sconosciute.
- `schema` e `schema_version` obbligatori; major sconosciuta = blocked.
- `request_id` UUID canonico; non è una chiave di idempotenza sufficiente da solo.
- `operation_id` deve essere presente nel registry locale; versione esatta supportata.
- Parametri validati due volte: schema pubblico e validatore semantico locale.
- La richiesta può abbassare timeout/limiti locali, mai aumentarli.
- L'ordine delle operazioni è esplicito; parallelismo disabilitato nella v1.
- Duplicati di operation ID sono rifiutati salvo che il registry dichiari esplicitamente la ripetizione sicura.
- La policy può rifiutare un'operazione anche se lo schema è valido.

### 5.3 Versionamento

Il contratto v1 è immutabile semanticamente. Modifiche incompatibili richiedono v2. Le aggiunte non devono essere accettate implicitamente: consumer e producer devono concordare la versione. Il manifest non può scegliere la versione del worker, il registry o la policy.

## 6. Identità e pinning

L'identità completa di una run è:

`run_identity = repository_id + repository_full_name + pr_number + base_ref + base_sha + head_ref + head_sha + request_blob_sha + request_sha256 + protocol_major`

Il digest del file manifest è SHA-256 dei byte esatti letti dal blob Git; il blob SHA Git viene conservato separatamente. Non sostituire l'uno con l'altro.

Preflight obbligatorio:

1. repository ID e full name corrispondono alla allowlist locale;
2. PR è open e draft;
3. head repository è quello atteso, non un fork non autorizzato;
4. base ref è allowlisted e base SHA è presente;
5. head ref/SHA sono validi e non vuoti;
6. label `tab:ready` è presente;
7. manifest esiste nel percorso fisso e supera tutti i controlli;
8. il profilo richiesto è ammesso dalla LocalPolicy;
9. spazio, permessi, lock, toolchain e budget sono sufficienti;
10. una seconda lettura GitHub prima dell'avvio conferma che PR, base, head e label non siano cambiati.

Il worker recupera il commit per SHA, non per branch name, e verifica che il commit checkoutato abbia esattamente l'head SHA atteso. Il branch può avanzare dopo il preflight: in quel caso il risultato resta riferito al vecchio SHA e non deve essere presentato come verifica della nuova head. Prima della pubblicazione il publisher rilegge PR/base/head; in caso di drift non pubblica un risultato come corrente e marca la run `stale` o `uncertain`.

## 7. Registry locale e capability policy

Il registry è codice/configurazione trusted installato separatamente dalla worktree PR. Ogni voce dichiara:

- ID e versione stabili;
- classe R/M/D;
- descrizione leggibile;
- schema parametri e validatore semantico;
- handler locale (riferimento statico, non import dinamico);
- target consentiti e precondizioni;
- effetti previsti e classificazione reversibilità;
- timeout e limiti output/risorse;
- necessità di autorizzazione one-shot;
- idempotenza e modalità di recovery;
- policy di report e artefatti;
- gate richiesto.

La policy locale contiene repository allowlist, branch base consentiti, operation ID abilitati, profili, percorsi locali fissi, limiti massimi, modalità di rete, comportamento di pubblicazione, dispositivo autorizzato e stato dei gate. È conservata fuori dal checkout, con permessi privati, backup e versione/digest nel journal. La PR non può scriverla o sovrascriverla.

La capability effettiva è:

`effective_capability = requested_operation ∩ local_registry ∩ local_policy ∩ current_gate ∩ one_shot_authorization`

Se un termine è assente, l'operazione è negata.

### 7.1 Classi e profili iniziali

| Profilo | Classe | Descrizione | Stato proposto |
|---|---:|---|---|
| `tab.audit.repository` | R | Auditor trusted sul tree PR come dati | Prima capability candidata |
| `tab.inspect.runtime` | R | Inventario Termux strettamente allowlisted | Non incluso nel primo round-trip |
| `tab.test.fixed-profile` | M | Runner trusted che invoca un profilo test fisso contro il tree PR | Gate separato, chiuso |
| `tab.build.fixed-profile` | M | Build riproducibile con target/output fissi | Gate separato, chiuso |
| `tab.publish.report` | D | Commento/label su GitHub | Capability publisher separata |
| `tab.publish.artifact` | D | Upload di un artefatto allowlisted | Fuori v1 |
| `tab.device.mutate` | D | Modifiche a Termux/Android/dati locali | Fuori perimetro |

Nella prima fase non si abilita `tab.test.fixed-profile`: anche se il comando è scelto dal registry, test runner e import del progetto possono eseguire codice della PR sotto lo stesso UID. Ambiente ridotto, `python -I`, worktree e process group non sono sandbox. La futura abilitazione richiede autorizzazione esplicita, analisi del rischio same-UID/egress, nessun segreto, limiti e gate dedicato. Il threat model alleggerito rende il rischio residuo una scelta consapevole, non un controllo inesistente.

## 8. Architettura dei moduli

Proposta di separazione logica, riutilizzando i moduli esistenti invece di riscriverli:

| Modulo logico | Responsabilità | Stato di partenza |
|---|---|---|
| GitHub adapter | Intake PR, lettura metadati/commenti/label | Esiste `pr_queue.py` / CLI |
| Request loader | Fetch manifest dal tree SHA, parse e schema | Da progettare/implementare |
| Identity validator | Repository/PR/base/head/fork/label/digest | Parzialmente in intake e worktree |
| LocalPolicy | Allowlist e grant locali | Esiste in linee TAB legacy; mapping PR-driven da consolidare |
| Operation registry | ID → handler trusted, schema e policy | Da definire per il nuovo percorso |
| Orchestrator | Sequenza one-shot e stato run | Parzialmente in `pr_verifier_cli.py` |
| Worktree manager | Mirror bare e checkout detached exact SHA | Esiste `pr_worktree.py` |
| Trusted auditor | Audit read-only del tree come dati | Esiste bundle R3.5.4 |
| Fixed runner | Profili di test/build locali | Esiste `tab_devtools`, hard-disabled |
| Journal/recovery | Stato locale persistente, lease e recovery | Smoke marker locale esistente; journal generale da progettare |
| Receipt builder | Report canonico e redazione | Publisher/report parziali esistenti |
| GitHub publisher | Commento e label, senza Contents write | Esiste `pr_report_publisher.py`; limiti in PR #174 |
| Artifact store | File privati locali e futuro upload selettivo | Solo storage report storico/legacy; upload remoto fuori v1 |

L'Android companion/RunCommand bridge è un adapter diverso e non deve essere usato come tunnel generico. Non è prerequisito per il trasporto GitHub API/Git.

## 9. Macchina a stati

Ogni run segue una sola transizione alla volta:

`discovered → validated → reserved → fetched → inspected → executed → verified → report_prepared → published`

Stati terminali/di arresto:

- `rejected`: richiesta invalida o non autorizzata, nessun effetto.
- `blocked`: prerequisito/gate/policy/risorsa mancante.
- `failed`: operazione terminata con errore noto.
- `stale`: PR/base/head cambiati prima dell'esecuzione o pubblicazione.
- `uncertain`: un effetto potrebbe essere avvenuto, ma non è possibile provarlo.
- `cancelled`: stop richiesto prima dell'effetto successivo.
- `passed_with_findings`: completata ma con finding non bloccanti esplicitamente ammessi.

Regole:

- Lo stato viene persistito prima di passare a una fase con effetti.
- Nessun salto di stato; transizioni e campi ammessi sono validati.
- Un processo riavviato non riprende automaticamente una fase esecutiva.
- Stati `executing`, `publishing` o `uncertain` dopo crash richiedono inspect/reconcile.
- Nessun takeover automatico di run/lease scaduti.
- La receipt registra lo stato finale e l'eventuale stato precedente incerto; non riscrive la storia.

## 10. Idempotenza, concorrenza e recovery

### 10.1 Chiavi distinte

- `request_id`: richiesta logica.
- `run_id`: tentativo specifico.
- `execution_key`: hash di repository ID, PR, base SHA, head SHA, manifest digest, operation ID/versione, parametri canonici e policy digest.
- `publication_key`: hash di execution_key + report schema/versione + report digest.

Una stessa execution_key non può essere eseguita una seconda volta automaticamente. Se la prima run è certamente terminata prima dell'effetto, una nuova run può essere creata con autorizzazione; se l'effetto è incerto, solo riconciliazione manuale.

### 10.2 Journal locale

Directory dedicata sotto HOME, fuori dal repository e dalle worktree, privata e versionata per schema. Ogni record contiene identità, fase, timestamps, digest, operation ID, esito, riferimenti ai log privati e publication status. Scrittura atomica no-overwrite o append-only con fsync dove supportato; lock locale esclusivo. Symlink, hard-link inattesi, owner/mode errati e file corrotti causano blocco.

Il journal non contiene token, contenuti personali o log grezzi. I log completi restano privati e bounded. Il journal deve sopravvivere al cleanup della worktree.

### 10.3 Limite multi-dispositivo

La v1 supporta **un solo dispositivo runner autorizzato** per repository/PR. Il lock filesystem protegge soltanto processi sullo stesso HOME; non è distribuito. GET commenti seguito da POST non è atomico e non garantisce exactly-once. Se in futuro servono più dispositivi, introdurre un coordinatore con primitive atomiche o un lease provider verificato; non simulare un lock distribuito con label GitHub.

### 10.4 Recovery

Comando read-only `inspect-run` mostra stato locale, receipt remota, SHA correnti, marker e possibili discrepanze. Non riprende, cancella o ripete. Un eventuale `reconcile-run` separato richiederà conferma esplicita e una scelta deterministica tra: riconoscere effetto completato, marcare fallito senza retry, autorizzare nuovo run con nuova execution_key oppure archiviare il record. Nessun comando di recovery esegue nuovamente l'operazione.

## 11. Receipt e report

La receipt è un documento di evidenza, non un comando né una prova di sicurezza assoluta. Deve includere:

- schema/versione, request_id, run_id, execution_key;
- repository ID/full name, PR, base/head refs e SHA;
- manifest blob SHA e SHA-256, policy digest, registry version, worker version;
- operation ID/versione, classe, parametri non sensibili canonici;
- timestamps per fase, durata, timeout e limiti effettivi;
- status, exit code, verifica dell'effetto, finding e test non eseguiti;
- piattaforma dichiarata dal runtime, versione Python/Git e profilo;
- report digest, publication key e URL/ID commento se verificato;
- indicazione esplicita di ciò che non è stato eseguito.

Non includere: token, env completo, HOME/path personali, hostname, dati personali, log grezzi, contenuto integrale del task, stack trace con percorsi locali, variabili di processo o dump. Le stringhe esterne sono limitate e sanitizzate. Il report pubblicato è un riepilogo allowlisted; i log dettagliati restano locali.

Stati semantici distinti:

- `requested`: dichiarato nel manifest;
- `authorized`: consentito dalla policy/grant;
- `started`: handler avviato;
- `completed`: processo terminato;
- `verified`: effetto/risultato controllato;
- `published`: receipt verificata su GitHub.

Un exit code 0 non implica automaticamente `verified`.

## 12. Pubblicazione GitHub

Il publisher resta separato dall'orchestratore e dal runner.

- PAT read/fetch e PAT publisher distinti; publisher letto soltanto quando una pubblicazione è richiesta e dopo la costruzione/validazione del report.
- PAT read usato per API read e fetch; PAT publisher con il minimo permesso necessario per commenti/label. Nessun Contents write nella v1.
- I processi auditor/test/build non ricevono alcun token né riferimenti a client autenticati.
- Il publisher accetta un oggetto report già validato, non testo arbitrario del runner.
- Prima della POST rilegge PR/base/head e verifica execution_key; dopo la POST effettua read-back e verifica marker, body digest e URL.
- La pubblicazione è idempotente per publication_key; commento già presente e identico = già pubblicato; marker duplicato o body diverso = conflict/uncertain.
- La label `tab:ready` non deve essere rimossa finché non è definita una transizione sicura e testata. In v1 preferire commento di receipt; le label di stato sono informative, non lock.
- Se GitHub risponde con timeout dopo POST, non ripetere: fare read-back; se il read-back non chiarisce, stato uncertain e intervento manuale.
- Nessun push, commit, branch creation, merge, release o upload artefatti.

Il preflight locale del PAT non dimostra i permessi effettivi. La verifica del permesso publisher deve essere un test sintetico autorizzato separato, con una sola pubblicazione su PR di prova. Nessun test di scrittura deve essere nascosto dentro doctor o smoke.

## 13. Limiti e budget iniziali proposti

I valori seguenti sono default conservativi da validare con test, non valori già misurati:

| Risorsa | Default proposto |
|---|---:|
| PR per invocazione | 1 |
| Operazioni per manifest | 8 |
| Manifest | 16 KiB |
| Profondità JSON | 8 |
| Risultato pubblico | 32 KiB |
| Log privato per operation | 2 MiB |
| Output catturato in memoria | 256 KiB |
| Timeout intake/preflight | 30 s |
| Timeout audit read-only | 180 s |
| Timeout singola operation | 300 s |
| Timeout totale run | 600 s |
| Retry automatici dopo effetto iniziato | 0 |
| Concorrenza locale | 1 run per execution_key |
| Concorrenza multi-device | disabilitata |

I limiti locali hanno sempre precedenza; il manifest può soltanto chiedere limiti inferiori. Il superamento di un limite termina il processo group best-effort, registra il motivo e blocca il retry automatico se l'effetto è incerto.

## 14. Classificazione dati e pubblicazione

| Dato | Locale | GitHub |
|---|---|---|
| SHA, operation ID, esito sintetico | Sì | Sì |
| Test count e durata | Sì | Sì, se utili |
| Finding redatti | Sì | Sì |
| Output dettagliato | Sì, bounded | No per default |
| Log raw | Sì, privato e limitato | No |
| Percorsi HOME/device | Sì | No |
| Token/env/credenziali | Solo store dedicato | Mai |
| Dati personali o file utente | Solo se autorizzati e necessari | Mai nel bridge standard |
| Artefatti build | Store privato | Solo capability futura con allowlist e review |

La redazione è difesa in profondità, non prova di assenza di segreti. La pubblicazione deve partire da campi allowlisted, non da un filtro su testo libero.

## 15. Fasi di attuazione e gate

### Fase 0 — Specifica e riconciliazione

- Review di questa specifica e di #174/#175/#176.
- Risolvere sovrapposizioni documentali prima di merge.
- Fissare schema request/receipt, registry, policy e transizioni.
- Definire il set minimo di operazioni read-only.
- Aggiornare decision log e roadmap soltanto dopo approvazione.

**Gate 0:** specifica approvata; nessuna modifica runtime.

### Fase 1 — Contratti e test offline

- JSON Schema request/receipt/report.
- Validatori semantici e canonicalizzazione parametri.
- Registry statico e LocalPolicy PR-driven.
- State machine e journal con crash injection.
- Fake GitHub API e bare remote; test drift, duplicate, malformed input, symlink, timeout, output overflow e publish uncertainty.

**Gate 1:** test offline completi e consumer indipendente valida gli stessi esempi; nessun dispositivo.

### Fase 2 — Trasporto read-only one-shot

- Intake di una sola PR selezionata; nessun loop.
- Fetch exact SHA e manifest.
- Auditor trusted sul tree PR come dati; nessun codice PR importato/eseguito.
- Receipt locale e report preparato; pubblicazione inizialmente disabilitata.

**Gate 2:** prova Linux/fake e revisione del diff; nessun PAT publisher necessario.

### Fase 3 — Round-trip Termux read-only

- Solo dopo autorizzazione esplicita del dispositivo: verifica installazione/pin del worker e doctor/self-test audit-only.
- Provisioning PAT read-only da parte dell'utente, mai in chat.
- Una singola PR sintetica, un solo device, foreground, comando manuale.
- Nessun polling, test/build PR, Goose o mutazione dati.
- Pubblicazione receipt soltanto dopo distinta autorizzazione per il test publisher.

**Gate 3:** prova completa su Termux con SHA e receipt verificati, log minimizzati e nessuna modifica al checkout personale o a main.

### Fase 4 — Operazioni di verifica con codice PR

- Registry per profili fissi e test mirati.
- Gate separato per eseguire codice PR; autorizzazione esplicita e one-shot.
- Environment senza credenziali, HOME/TMP temporanei, timeout/output/resource cap, process group cleanup.
- Dichiarare il rischio residuo same-UID ed egress; non chiamare il profilo sandbox.
- Nessuna installazione automatica di dipendenze non pin-nate; lockfile e cache controllate.

**Gate 4:** test di regressione su casi malevoli/sbagliati, prova controllata autorizzata e approvazione esplicita del rischio. Il superamento non abilita automaticamente build, mutazioni o Goose.

### Fase 5 — Polling foreground bounded

- Soltanto dopo stabilità del one-shot.
- Opt-in locale, max cicli e budget, stop file esterno, lock, backoff e nessuna esecuzione senza policy/grant.
- Un solo device; nessun servizio background/Android scheduler.

**Gate 5:** prove Termux di stop, crash, batteria/riavvio e assenza duplicazioni.

### Fase 6 — Capability mutative e artefatti

- Operazioni M/D una per volta, con dry-run, backup, rollback e conferma immediata.
- Publisher artefatti con allowlist path/estensioni/dimensioni, scansione, checksum e review; permesso GitHub dedicato.
- Nessun Contents write prima di una decisione separata.

### Fase 7 — Autonomia locale e indipendenza dal trasporto

- Task store locale, memoria operativa, scheduler locale e recovery indipendenti da GitHub.
- GitHub diventa un adapter opzionale e disconnettibile.
- Goose resta un adapter eventuale, dietro capability e gate propri.

## 16. Test plan obbligatorio

### Contratto e input
- JSON valido/minimale, campi mancanti, extra, duplicati, tipi errati, numeri bool, NaN, UTF-8 invalido, payload/depth/array oltre limite.
- Operation ID sconosciuto/versione non supportata/parametri fuori range.
- Parametro tentativo di introdurre shell, path, env o URL.
- Manifest alterato tra lettura e uso; blob SHA e SHA-256 discordanti.

### Identità e Git
- Repo ID/name errati, fork, PR chiusa/non draft/no label, base non allowlisted.
- Head/base cambia tra intake, fetch, pre-run e pre-publish.
- Commit SHA inesistente, fetch parziale, worktree sporca o HEAD diverso.
- Branch name riutilizzato ma SHA differente.

### Stato e recovery
- Crash dopo reservation, fetch, audit, esecuzione, report, POST e read-back.
- Due processi stesso HOME; marker preesistente; journal corrotto o permessi errati.
- Esito processo terminato ma receipt assente; receipt presente ma journal incompleto.
- Stop richiesto tra fasi; timeout e output overflow.
- Nessun resume/takeover/retry automatico su stato incerto.

### Publisher
- PAT assente/malformato/permessi insufficienti.
- POST 401/403/422/5xx/timeout; commento creato ma risposta persa.
- Doppio commento, marker collision, body diverso, head drift.
- Read-back conferma, nega o non chiarisce la pubblicazione.
- Nessun token nei log, report o process env del figlio.

### Integrità e dati
- Symlink/hard-link, file non regolare, owner/mode errati, path traversal.
- Output contenente token canary, HOME, email, numeri e path locali.
- Report con campi sconosciuti o dimensione oltre limite.
- Verificare che report pubblico contenga solo allowlist e che log privati restino fuori dalla worktree/Git.

### Test di non-capacità
- La PR non può scegliere comando, argv, interpreter, env, cwd, path, URL o registry.
- La PR non può modificare LocalPolicy o gate.
- Nessun task può far partire polling, Goose, publisher o profilo test senza grant.
- Nessuna operazione modifica checkout personale o main.
- Un risultato CI verde non modifica lo stato dei gate.

## 17. Osservabilità e diagnostica

Ogni fase emette eventi strutturati con `run_id`, fase, timestamp, durata, esito e codice errore stabile. Non registrare body HTTP, header, token, env o stdout grezzo nei log operativi. Gli errori pubblici sono sintetici; il dettaglio resta in file privati bounded.

Codici iniziali suggeriti:

- `REQUEST_INVALID`, `SCHEMA_UNSUPPORTED`, `OPERATION_UNKNOWN`, `POLICY_DENIED`
- `REPOSITORY_MISMATCH`, `PR_NOT_READY`, `BASE_DRIFT`, `HEAD_DRIFT`, `MANIFEST_MISMATCH`
- `WORKTREE_FAILED`, `AUDIT_FAILED`, `TIMEOUT`, `OUTPUT_LIMIT`, `RESOURCE_LIMIT`
- `RUN_ALREADY_RESERVED`, `JOURNAL_INVALID`, `RECOVERY_REQUIRED`, `PUBLISH_UNCERTAIN`
- `CREDENTIAL_UNAVAILABLE`, `PUBLISH_PERMISSION_DENIED`, `REPORT_REDACTION_FAILED`

Le diagnostiche devono indicare il passo correttivo senza rivelare segreti o path personali.

## 18. Rischi residui e scelte esplicite

- Stesso UID: codice PR eseguito in futuro potrebbe leggere/scrivere risorse accessibili all'utente Termux. Nessun worktree o env pulito elimina questo rischio.
- Egress: il processo può usare la rete se non esiste un controllo OS verificato. Timeout e allowlist di comandi non sono firewall.
- GitHub: API e label non sono un coordinatore atomico; la concorrenza multi-device è esclusa.
- Token: PAT con permessi inadeguati può far fallire la pubblicazione dopo il lavoro; per questo il test di permesso è separato e il journal conserva l'esito.
- Redazione: scanner euristici possono avere falsi positivi/negativi; la allowlist di campi è il controllo primario.
- Android: sospensione processi, rete e storage possono cambiare; la CI Linux non certifica Termux.
- Dipendenze: installazioni dinamiche o script di build possono introdurre effetti non previsti; non sono ammesse automaticamente.

Questi rischi non aprono capability. Ogni accettazione del rischio è specifica per fase e non si propaga automaticamente alla successiva.

## 19. Criteri di completamento del primo ciclo

Il primo ciclo è dimostrato soltanto quando, con autorizzazione esplicita:

1. una PR sintetica e draft con manifest valido è individuata da una singola invocazione manuale;
2. repository/PR/base/head e manifest sono verificati e registrati;
3. il commit esatto viene recuperato e la worktree corrisponde allo SHA;
4. l'auditor trusted tratta i file PR come dati e non esegue codice PR;
5. il journal registra fasi ed esiti e sopravvive al processo;
6. la receipt locale è verificabile e minimizzata;
7. un test publisher separato pubblica e rilegge una receipt di prova, se autorizzato;
8. nessun checkout personale, main, dato utente o configurazione runtime viene modificato;
9. i casi di drift, crash, duplicazione e incertezza terminano fail-closed;
10. evidenze Termux sono distinte da CI Linux e test mock.

Fino a quel momento lo stato è **progettato / implementato parzialmente / verificato parzialmente**, mai "bridge operativo".

## 20. Decisioni richieste per l'adozione

Questa proposta assume, coerentemente con D-026/D-028 e la roadmap:

- PR draft come task envelope; manifest JSON fisso come contratto macchina.
- Una sola PR e una sola operazione per run nel primo rilascio effettivo (il limite di 8 nel formato è riservato all'evoluzione, ma la LocalPolicy v1 impone 1).
- Primo round-trip senza esecuzione codice PR.
- Un solo dispositivo runner.
- Commento receipt come unico output remoto; niente artefatti o Contents write.
- Esecuzione test/build, polling, Goose e mutazioni fuori dal gate iniziale.
- Termux principale come target, con rischio same-UID esplicitamente residuo e non chiamato sandbox.

Ogni variazione a queste assunzioni richiede una decisione registrata e aggiornamento della specifica.

## 21. Mappatura con il lavoro esistente

| Elemento esistente | Riutilizzo previsto | Attenzione |
|---|---|---|
| `pr_queue.py` / `pr_queue_cli.py` | Intake GraphQL bounded e selezione PR | Non confondere label con autorizzazione |
| `pr_worktree.py` | Mirror bare e checkout detached exact SHA | Verificare SHA e cleanup senza toccare checkout utente |
| Auditor R3.5.4 | Auditor trusted installato separatamente | Solo read-only, output bounded |
| `pr_verifier_cli.py` | Orchestrazione one-shot esistente | Separare request loader, journal e state machine |
| `tab_devtools.py` | Futuri profili test/build fissi | Gate resta chiuso; stesso UID/egress residui |
| `pr_report_publisher.py` | Commento/label report | #174 evidenzia marker, permessi e concorrenza cross-device |
| `bridge_smoke_cli.py` | Evidenza di smoke fixed-byte manuale | Non è il dispatcher generale; marker monouso richiede recovery manuale |
| Legacy inbox/claim | Solo riuso selettivo | Non introdurre due task authority parallele |
| Android companion bridge | Adapter Android separato | Non è il trasporto GitHub–Termux |

## 22. Registro di attuazione

Prima di ogni fase creare una issue/PR con: scope, file, prerequisiti, gate, test, rollback, autorizzazione richiesta e definizione di completamento. Le fasi non si attivano per il solo fatto che la precedente abbia CI verde. Il passaggio richiede evidenza specifica dell'ambiente e approvazione del relativo gate.

La specifica deve essere aggiornata quando un'implementazione reale dimostra che un'assunzione è falsa o incompleta; non si devono anticipare risultati runtime nella documentazione.


## Appendice A — Contratto request v1, forma normativa

Questa appendice rende esplicita la forma minima del manifest. È una specifica progettuale, non ancora un file schema adottato. Il futuro file JSON Schema deve usare Draft 2020-12, `additionalProperties: false` a ogni livello e testare gli esempi validi/invalidi.

### A.1 Campi e semantica

| Campo | Tipo | Obbligo | Regola |
|---|---|---:|---|
| schema | stringa | sì | valore esatto `termoose.tab.request` |
| schema_version | intero | sì | valore esatto `1` |
| request_id | UUID string | sì | UUID canonico lowercase |
| intent | enum | sì | `verify` soltanto nella v1 |
| operations | array | sì | esattamente 1 elemento nel profilo alpha |
| operations[].operation_id | stringa | sì | ID registry locale |
| operations[].operation_version | intero | sì | versione handler supportata |
| operations[].parameters | object | sì | schema specifico dell'operation ID |
| operations[].required | boolean | sì | false consente solo skip esplicito, non fallback |
| acceptance.required_result | enum | sì | `passed` o `passed_with_findings` |
| acceptance.allow_findings | boolean | sì | deve essere coerente con required_result |
| requested_limits.timeout_seconds | intero | sì | 1..600; policy può imporre meno |
| requested_limits.max_report_bytes | intero | sì | 1024..32768; policy può imporre meno |

Nella v1 alpha `operations` deve contenere un solo elemento e `required` deve essere true. Non si supportano dipendenze tra operation, condizioni, espressioni, template, variabili o output-to-input. Il supporto multi-operation è una futura estensione compatibile solo se vengono definite semantiche di transazione e recovery.

### A.2 Regole semantiche aggiuntive

- `intent=verify` è l'unico intento ammesso; non esiste un intent generico `execute`.
- `required_result=passed_with_findings` è valido soltanto con `allow_findings=true`.
- `required_result=passed` richiede `allow_findings=false`.
- L'assenza di un'operazione opzionale non viene interpretata come successo.
- `parameters` non può contenere chiavi riservate come `command`, `argv`, `shell`, `cwd`, `path`, `env`, `url`, `token`, `executable`; gli schemi operation-specific devono inoltre rifiutare ogni proprietà non dichiarata.
- I limiti richiesti sono un tetto dichiarato dall'autore, non un diritto: il worker calcola `effective_limit = min(requested_limit, local_policy_limit)`.
- Il manifest non può scegliere la piattaforma, il device ID, il PAT, il worker version, il registry digest o il path della policy.

## Appendice B — Receipt v1 e journal

### B.1 Receipt pubblicabile

La receipt pubblicabile è un riepilogo derivato dal journal locale e costruito tramite allowlist di campi. Non deve essere la serializzazione del journal completo.

Campi normativi proposti:

| Campo | Tipo | Descrizione |
|---|---|---|
| schema | string | `termoose.tab.receipt` |
| schema_version | integer | `1` |
| request_id | UUID | richiesta logica |
| run_id | UUID | singolo tentativo |
| execution_key | SHA-256 hex | identità canonica della run |
| repository | object | id numerico e full_name allowlisted |
| pull_request | object | number, base_ref/base_sha, head_ref/head_sha |
| request | object | path fisso, Git blob SHA, SHA-256 byte digest |
| worker | object | versione, registry_version, policy_digest |
| operation | object | operation_id/versione, classe R/M/D |
| result | object | status, started, completed, verified, exit_code |
| timing | object | started_at, completed_at, duration_ms |
| limits | object | timeout_seconds, max_output_bytes, report_bytes |
| evidence | object | report_digest, checks summary, findings summary |
| publication | object | status, comment_id/url se verificati |
| limitations | array[string] | ciò che non è stato eseguito/verificato |

Vincoli:
- Timestamp RFC 3339 UTC con suffisso Z.
- SHA e digest lowercase esadecimali a lunghezza fissa.
- `exit_code` può essere null soltanto se il processo non è stato avviato.
- `completed=true` non implica `verified=true`.
- `publication.status` enum: `not_requested`, `pending`, `published`, `uncertain`, `failed`.
- `result.status` enum: `passed`, `passed_with_findings`, `failed`, `blocked`, `rejected`, `stale`, `uncertain`, `cancelled`.
- La receipt pubblica non include parametri sensibili o contenuti arbitrari. Per i parametri, pubblicare solo un sottoinsieme dichiarato nel registry o il digest canonico.
- `comment_id` e URL sono valorizzati solo dopo read-back remoto che confermi marker e contenuto.

### B.2 Journal locale

Il journal locale è più dettagliato ma non è sincronizzato integralmente su GitHub. Ogni evento è append-only e contiene:

- sequence monotona per run;
- run_id ed execution_key;
- fase precedente e successiva;
- event code stabile;
- timestamp UTC e monotonic elapsed;
- digest dei dati d'ingresso/uscita;
- riferimenti relativi a log privati;
- stato di pubblicazione e read-back;
- versione worker/registry/policy.

Il journal non contiene token, contenuti personali, env completo, output grezzo o path assoluti. I riferimenti ai log sono ID interni; la risoluzione in path avviene soltanto localmente.

### B.3 Canonicalizzazione e digest

Per calcolare execution_key:
1. validare il manifest;
2. normalizzare esclusivamente secondo una regola versionata: JSON UTF-8, chiavi object ordinate lessicograficamente, nessuno spazio non significativo, numeri interi soltanto per i limiti, stringhe Unicode mantenute senza normalizzazione implicita;
3. calcolare SHA-256 dei byte canonici dei soli campi di identità;
4. concatenare i digest con un encoding length-prefixed/versionato, mai con separatori ambigui;
5. registrare l'algoritmo come `tab-execution-key-v1`.

Non usare `repr()`, serializzazione dipendente dal runtime o hash Python. Una futura implementazione deve avere fixture canoniche condivise e risultati identici tra Python e Node.js.

## Appendice C — Modello dati della LocalPolicy

La policy è installata localmente, fuori da checkout/worktree e scrivibile soltanto dall'utente Termux. La struttura logica minima è:

```json
{
  "schema": "termoose.tab.local-policy",
  "schema_version": 1,
  "policy_id": "termux-primary-alpha",
  "enabled": true,
  "repository_allowlist": [
    {
      "repository_id": 1473002773,
      "full_name": "FrancescoCognome/termoose",
      "base_refs": ["main"],
      "allowed_head_repository_id": 1473002773
    }
  ],
  "operation_grants": {
    "tab.audit.repository@1": {
      "enabled": true,
      "max_timeout_seconds": 180,
      "max_report_bytes": 32768,
      "requires_one_shot_authorization": true
    }
  },
  "runtime": {
    "max_concurrent_runs": 1,
    "max_total_seconds": 600,
    "allow_background": false,
    "allow_multi_device": false
  },
  "publication": {
    "enabled": false,
    "allow_comment": false,
    "allow_labels": false,
    "allow_artifacts": false
  }
}
```

Questo è un esempio illustrativo, non una configurazione da installare. La policy effettiva deve avere schema rigoroso, digest, backup e test di caricamento fail-closed. I valori `enabled` e i grant dell'esempio non autorizzano alcuna attività reale.

La policy non deve contenere token in chiaro. La posizione del token è un riferimento locale fisso al credential store; il manifest non può selezionarlo. La policy non può essere caricata dalla worktree PR né aggiornata da un task.

## Appendice D — Errori e retry policy

| Codice | Fase | Stato | Retry automatico |
|---|---|---|---|
| REQUEST_INVALID | parse/validate | rejected | no |
| SCHEMA_UNSUPPORTED | parse/validate | rejected | no |
| OPERATION_UNKNOWN | registry | rejected | no |
| POLICY_DENIED | authorize | blocked | no |
| REPOSITORY_MISMATCH | intake | blocked | no |
| BASE_DRIFT / HEAD_DRIFT | preflight | stale | solo nuova run dopo nuova lettura |
| MANIFEST_MISMATCH | fetch | blocked | no |
| WORKTREE_FAILED | fetch | failed/uncertain | no se checkout parziale non riconciliato |
| TIMEOUT_BEFORE_EFFECT | operation | failed | nuova run solo dopo verifica che nessun effetto è iniziato |
| TIMEOUT_AFTER_EFFECT_START | operation | uncertain | no |
| OUTPUT_LIMIT | operation | failed/uncertain | no se non è provato che l'effetto non sia iniziato |
| JOURNAL_INVALID | recovery | blocked | no |
| PUBLISH_PERMISSION_DENIED | publish | failed | nessuna ripetizione automatica |
| PUBLISH_RESPONSE_LOST | publish | uncertain | read-back; mai ripetere POST prima della riconciliazione |
| REPORT_REDACTION_FAILED | report | blocked | no |

La retryability è sempre subordinata a una prova che l'effetto precedente non sia iniziato. Un codice errore non può da solo autorizzare il retry.

## Appendice E — Decisioni da congelare prima dell'implementazione

1. Confermare il percorso fisso del manifest e il fatto che il body PR sia solo descrittivo.
2. Confermare una sola operazione per run nel primo alpha.
3. Definire il set esatto di operation ID read-only e i parametri di ciascuno.
4. Scegliere se la prima receipt resta soltanto locale o se il publisher viene verificato con una PR sintetica separata.
5. Definire il credential store Termux effettivo e verificare la separazione read/publisher senza chiedere token in chat.
6. Definire il formato del journal e la procedura manuale di recovery.
7. Definire l'unico dispositivo runner e la procedura per revocarlo/sostituirlo.
8. Definire se il primo round-trip è interamente manuale e foreground (raccomandato).
9. Mantenere chiusi i gate test/build PR, polling, artifact upload, Goose e mutazioni.
