# TAB — bridge GitHub–Termux

**Stato:** runbook per lo smoke fixed-byte storico e per il flusso manuale PR-pinned V1-A/V1-B; non è una procedura di dispatch generale.

Il contratto è documentato in [DISPATCHER.md](DISPATCHER.md). Il routing locale foreground V1-A/V1-B è IMPLEMENTATO e integrato in main tramite PR #359; dispatch remoto, polling persistente e webhook restano NON ATTIVI.

## Stato live consolidato — 1 gennaio 2027

La baseline di partenza della riconciliazione documentale è `main` @ `87ca652bfab0ac6ff0b79b53665a71139caf0bde` (post-merge PR #391); PR #392 è stata poi integrata con merge commit `8eae6b13574cbfbe228813d808f4fe5ca1ede5e0`. Le PR #371 (framing HTTP), #375 (source inspect read-only), #374 (roadmap incremental-first), #381 (cache intent), #383 (guard JSON decodificato), #386 (sintesi strategica e protocollo review), #387 (runbook bridge), #388 (riallineamento documentale) e #389 (parsing JSON rigoroso) sono integrate. PR #390 ha riallineato README, roadmap e runbook, eliminando istruzioni operative legacy non ripetibili; PR #391 ha corretto il riepilogo operativo e la baseline; PR #392 ha chiarito lo snapshot documentale; CI exact-head run `53125461582` PASSED. CI exact-head run `53122517023` e post-merge run `53122677094` sono PASSED. La baseline Termux verificata è `42a5daa7ca4827c24b90c492f66837dc494ba05d`, sincronizzata sul dispositivo il 1 gennaio 2027; il merge di questa PR documentale non aggiorna il dispositivo e non implica ulteriori verifiche Android/Termux.

La correzione cache #381 elimina la collisione fra richieste con prefisso condiviso usando il testo completo; #383 aggiunge controlli sul contenuto JSON decodificato nei tool arguments e test di regressione. #375 aggiunge `tab.source.inspect.v1`, locale/read-only, non grantable e non dispatchable. Il 1 gennaio 2027 questa capability è stata TESTATA e VERIFICATA su Termux per il target allowlisted `mercury-agent-v1.5.7`: manifest e integrità blob `verified`, 2.694 file inventariati, soli file regolari privati; nessuna rete, esecuzione sorgente, credenziale o mutazione GitHub. L'evidenza e i limiti sono registrati nell'[issue #255, commento di verifica Termux](https://github.com/FrancescoCognome/termoose/issues/255#issuecomment-8290973135). La prova non attesta la provenienza upstream (tag unsigned), non certifica un sandbox OS e non verifica l'esecuzione di Mercury/Goose. Le integrazioni #381 e #383 restano validate in CI Linux/offline: non sono coperte da questa prova Termux.

Il primo ciclo manuale V1-A/V1-B del 30–31 dicembre è stato eseguito sulla PR #370, poi chiusa come superata dal fix cache integrato in #381. La prova storica resta valida come evidenza del singolo POST e della successiva riconciliazione GET-only, ma non come attestazione indipendente del dispositivo. La receipt resta `self-reported`; `request_digest_verified=false`; run e stage restano `IN_DOUBT`; grant `consumed`; audit originario `findings`, non `clean`. Nessun retry o completamento artificiale è stato eseguito.

Dettagli e limiti: [Evidenza operativa del ciclo receipt #370](../archive/E2E_RECEIPT_RECONCILIATION_2026-12-31.md). Dispatch remoto, polling persistente, webhook esecutivi, Goose e shell remota restano NON ATTIVI.

## Stato aggiornato — 30 dicembre 2026

La baseline del codice bridge è `9442b52aea41f25c8d08db6553b8da41241bbe87` (squash merge PR #367); il main corrente include anche PR #368, che aggiorna soltanto documentazione e catalogo. Le PR #354, #356, #357, #358, #359, #364, #365, #366, #367 e #368 sono merged. PR #359 integra il dispatcher locale foreground V1-A/V1-B; PR #366 aggiunge test d'integrazione offline della catena task→Draft PR→adapter→dispatcher (CI #3892: 1051 test TAB; post-merge #3893 **PASSED**). PR #367 termina l'intero process group del launcher Android su timeout/overflow (CI #3894: 1052 test TAB; post-merge #3895 **PASSED**). CI Linux/offline non certifica Android/Termux. Nessuna capability remota è stata attivata.

La prova V1-A su Termux del 29 dicembre ha completato prepare e audit trusted sulla revisione allora fissata della PR #354: fetch anonimo, workspace privata detached, 9 controlli auditor e 11 finding secret-scan. L'esito resta `findings`, non `clean`; il triage contestuale è limitato e non equivale a una nuova scansione. La prova precede l'ultimo aggiornamento della head PR #354 e non va estesa alla revisione finale merged. Nessuna receipt è stata pubblicata in quella prova. Il 30 dicembre il routing locale V1-A della PR #359 è stato verificato su Termux alla head `c7f46d4479b51a0980e44e86948bacc8dec8ff96` (base `e369b9f30b0fc18efcca980c1da742d398d7a998`): workflow `completed`, fetch anonimo, report persistence disabilitata, nessuna credenziale letta e nessuna mutazione GitHub. L'audit ha restituito `findings` (11/9, tutti `secret-scan`, exit 1), non clean; il triage contestuale non cambia l'esito scanner. Receipt locale self-reported, non pubblicata. V1-B non è stata invocata.

### Quarta prova manuale V1-A su Termux — PR #369, 30 dicembre 2026

La prova PR-pinned ha completato `prepare` e `audit_trusted` sul repository `FrancescoCognome/termoose`, PR #369, base `b3d47b39e5f76d9ee0250f78d2dc51a362788c98` e head `6dda62bdda648f47b2306f3fdec9e3c779957c8d`. Il fetch è stato anonimo; `identity_matches=true`, `auditor_preflight=passed`, workspace privata e detached. Nessuna credenziale è stata letta; durante l'audit non è stato effettuato accesso GitHub; la persistenza del report era disabilitata e il codice PR non è stato eseguito. Il workflow è `completed`, ma l'audit resta `findings`: 11 finding su 9 controlli, tutti `secret-scan`, `exit_code=1`. Il triage contestuale dei frammenti esatti non ha identificato credenziali operative nei contesti esaminati; non modifica né riclassifica il risultato originale dello scanner. La receipt è rimasta locale e self-reported, non pubblicata. V1-B, POST, polling e mutazioni di label non sono stati invocati. Questa prova verifica V1-A locale su una head PR corrente, non il ciclo end-to-end né la pubblicazione/readback della receipt.

### Polling e dispatcher: stato distinto

- **PR-first alpha:** la PR draft è il work envelope primario (D-028). `GitHubPrQueueClient` e `pr_cluster_audit_cli --discover-ready` consentono discovery one-shot, foreground e read-only di PR draft eleggibili; la CLI verifica repository, base/head e label, quindi richiede il grant locale prima di V1-A. È un consumer specifico, non un dispatcher generale.
- **Task inbox legacy/compatibile:** `poll-once --anonymous-fetch` e `poll-bounded` interrogano la vecchia inbox task. Il test Termux del 28 dicembre ha restituito `no-pending-tasks`; `poll-bounded` resta un loop foreground limitato a massimo 10 cicli e non è un servizio persistente.
- `pr_cluster_dispatcher.py` implementa il routing locale foreground per le sequenze V1-A prepare→audit e V1-B receipt-publish, verso consumer statici che mantengono grant e policy distinti. Non effettua polling/discovery e non crea grant. Il dispatcher generale che coordina PR discovery e più famiglie di workflow resta da implementare. Tutti gli operation ID restano `dispatch_enabled=False`.
- Al controllo del 30 dicembre non risultavano PR aperte con label `tab:ready`, né issue task aperte con label `task`. `tab:ready` è soltanto un segnale di discovery, non un'autorizzazione; non sono state modificate label.
- Non sono attivi polling persistente/background, dispatch automatico o webhook. Nessuna di queste capability viene attivata da questa documentazione.

### Percorso task inbox compatibile (non primario)

La pipeline task esistente e l'adapter `task_pr_audit_cli` / `audit_published_task_pr_once()` sono integrati in `main` tramite PR #342/#343. L'adapter accetta soltanto il risultato trusted di una Draft PR già pubblicata, rilegge la PR con GET anonimo e verifica i pin, quindi riusa il consumer V1-A con grant locale. **Il percorso non è ancora stato verificato su Termux con una workspace task reale già modificata e in stato `checks-passed`.** La pipeline non applica da sola le modifiche: serve un'attività locale trusted; Goose resta hard-disabled. Questo percorso resta compatibile con la pipeline precedente e non sostituisce la PR draft come work envelope primario dell'alpha.


## Confini e prerequisiti — smoke fixed-byte storico (NON RIPETERE)

Questi dettagli descrivono esclusivamente la prova B2 storica, non una procedura operativa corrente. Il comando accettava una sola PR draft del repository previsto, con base `main`, label `tab:ready` e head SHA fornito esplicitamente. Recuperava il commit esatto e leggeva soltanto `tests/bridge_smoke/smoke.py`; il Git blob SHA ammesso era `f42fc4630badf6df64906644c733737524ac0e88`. Nessun altro file della PR veniva eseguito.

Il payload usava Python `-I -S`, nonce casuale, ambiente figlio senza credenziali, timeout di 5 secondi e output limitato. La receipt era redatta, verificata con read-back esatto e legata a PR/base/head; il publisher legacy tentava poi la rimozione di `tab:ready`. Questa capacità non è autorizzata per nuove prove.

## PAT distinti — requisiti storici, non istruzioni di bootstrap

I permessi riportati sotto descrivono le credenziali usate nelle prove storiche; non autorizzano a creare, leggere, ruotare o riutilizzare un PAT publisher. Le autorizzazioni one-shot publisher sono consumate e nessun ulteriore uso è autorizzato. Non eseguire i comandi di setup publisher riportati più avanti senza una nuova decisione esplicita del proprietario.

Per le prove storiche erano previsti due fine-grained PAT, entrambi limitati a **Only select repositories → FrancescoCognome/termoose**, con scadenza breve (30 giorni per la prova iniziale).

Per la rotazione del 23 dicembre 2026, il proprietario ha scelto una scadenza di **90 giorni per il nuovo PAT READ**. È una scelta esplicita del proprietario rispetto alla raccomandazione iniziale di 30 giorni; non implica che la stessa scadenza sia stata scelta per il PUBLISHER.

- **Read/fetch:** Metadata read, Contents read, Pull requests read.
- **Publisher:** Metadata read, Pull requests read, Issues read/write. Non concedere Contents write, Actions, Workflows, Administration, Secrets o Deployments.

Il permesso GitHub `Issues: write` è repository-wide, non limitato a commenti/label. L'allowlist applicativa locale restringe le richieste del publisher ma non riduce il permesso del PAT.

I due token sono conservati in file distinti dentro una directory privata di configurazione locale (directory `0700`, file `0600`); symlink e permessi insicuri sono rifiutati. I percorsi effettivi restano esclusivamente sul dispositivo e non vanno riportati nel repository, in chat o nei report. Non incollare token in chat, repository, comandi o variabili d'ambiente.

Le procedure di bootstrap qui riportate sono storiche. Non creare o ruotare credenziali publisher e non leggere il file publisher; un eventuale uso futuro richiede una nuova decisione esplicita e un grant separato. Le prove read-only possono usare soltanto il token READ già presente e secondo un'autorizzazione operativa distinta.

```bash
# Esempi storici di setup; non eseguire il setup publisher senza nuova autorizzazione.
python -m coordination.worker.pr_token_setup --purpose read
python -m coordination.worker.pr_token_setup --purpose read --check
```

Nei comandi storici, `READ_TOKEN_FILE` era definito soltanto nella sessione shell locale e puntava al file read/fetch privato; non salvare mai il valore nel repository né condividerlo.

## B2 — smoke manuale storico (NON RIPETERE)

Il percorso `bridge_smoke_cli` descritto in questa sezione appartiene alla prova fixed-byte storica. **Non eseguire nuovamente il comando e non creare PR/label di test per riattivarlo.** Il vecchio call-site usa il publisher legacy che combina POST della receipt e DELETE di `tab:ready`, senza il grant separato del consumer receipt-only.

Le autorizzazioni one-shot per il publisher usate nelle prove storiche sono consumate. Non è autorizzato alcun ulteriore uso del PAT publisher, POST di receipt o mutazione di label. La migrazione dei call-site legacy e il lifecycle dequeue/requeue restano soggetti alla decisione proprietario separata tracciata nell'[issue #249](https://github.com/FrancescoCognome/termoose/issues/249). Per nuove attività software usare soltanto il percorso receipt-only separato, senza invocarlo su GitHub live in assenza di una nuova autorizzazione esplicita.

### Evidenza B2 post-rotazione — 23 dicembre 2026

La prova manuale autorizzata è stata eseguita sulla PR [#209](https://github.com/FrancescoCognome/termoose/pull/209), head `8ed9fd3d1f58bfc8b229237e511b331d9efd057f`, base `76e2bb8f0343afa4d1fc6cc0840c8f5e5dc0a9de`, usando esclusivamente `tests/bridge_smoke/smoke.py` con blob SHA `f42fc4630badf6df64906644c733737524ac0e88`. Output: `status=passed`, `stage=published`, `platform=android`, `general_execution_gate=closed`, `goose=not-invoked`, `publication=published`; nessuna credenziale è stata passata al processo figlio. La receipt [#7998181448](https://github.com/FrancescoCognome/termoose/pull/209#issuecomment-7998181448) è stata riletta da GitHub e lega il risultato alla PR/base/head/blob esatti. Il comando ha riportato `label_removal.status=removed`; il connector non ha consentito una conferma indipendente dello stato finale della label. La PR è stata chiusa senza merge; il branch è conservato. Questa prova dimostra soltanto il percorso fixed-byte e l'uso consentito del publisher per la receipt, non apre il gate generale.

## B3 — audit read-only

Su una PR reale autorizzata, verificare repository, stato open/draft, base `main`, head SHA e prefisso branch (`feat/`, `feature/`, `fix/`, `docs/`, `chore/`). Copiare il numero PR e gli SHA completi di base e head dalla stessa revisione live. Il verifier non usa più la coda `tab:ready`: la label non è un'autorizzazione e non è richiesta per questa selezione PR-pinned.

```bash
python -m coordination.worker.pr_verifier_cli \
  --repository FrancescoCognome/termoose \
  --pr-number N \
  --expected-base-sha BASE_SHA \
  --expected-head-sha HEAD_SHA \
  --token-file "$READ_TOKEN_FILE"
```

Sostituire `N`, `BASE_SHA` e `HEAD_SHA` con i valori verificati della PR selezionata. **Non usare `--publish-report`:** è un'opzione legacy che richiama il publisher combinato commento + DELETE di `tab:ready`, separato dal consumer receipt-only e non autorizzato per nuove invocazioni. Il percorso corrente resta audit locale senza pubblicazione. Se uno SHA cambia tra preflight e fetch, il verifier deve bloccarsi; non ripetere con SHA aggiornati senza una nuova verifica umana.

Il lock `~/.config/termoose/pr-verifier.lock` serializza l'intera invocazione tra processi che condividono lo stesso HOME. È un lock locale, non distribuito: non coordina altri dispositivi e non offre exactly-once cross-device. Il file è persistente e non va cancellato mentre il verifier è attivo.

Il report può restituire `findings`: leggerli e distinguerli da errori di esecuzione. La receipt non trasforma un audit con finding in un audit `clean`.

### Budget del primo fetch PR-pinned

Nel percorso PR-pinned, i GET REST di PR, commit metadata e tree sono anonimi perché il repository corrente è pubblico. Il file READ viene letto soltanto dopo il preflight dell'auditor trusted e il token è passato al processo Git di fetch; i riferimenti applicativi al token vengono rimossi prima dell'audit PR, senza garanzia di zeroizzazione fisica della memoria Python. Il vecchio comando GraphQL di coda e lo smoke storico restano percorsi separati e autenticati: non fanno parte del primo cluster PR-pinned. 

Prima del fetch Git, il verifier risolve lo SHA del tree dal commit head (`GET /git/commits/{head_sha}`) e richiede un tree snapshot ricorsivo per quello SHA (`GET /git/trees/{tree_sha}?recursive=1`). Il preflight blocca tree troncati, path assoluti o traversal, componenti `.git`, symlink, submodule e modalità non regolari. Limiti locali correnti:

- massimo 10.000 entry tree e 5.000 file;
- massimo 5 MiB per file e 50 MiB aggregati;
- profondità massima 32 componenti e path massimo 1.024 byte UTF-8;
- lo SHA del tree restituito da GitHub deve coincidere con `HEAD^{tree}` dopo il fetch;
- la materializzazione viene controllata durante e dopo il checkout: conteggio e byte effettivi devono coincidere con il preflight.

Su un mirror nuovo il fetch usa `--depth=128`; se il mirror esistente è già shallow, usa una sola richiesta `--deepen=128` per quella invocazione, senza invocare `--unshallow`. La profondità incrementale è limitata a 128 commit per richiesta; se la relazione di ancestry base/head non è verificabile dopo il fetch, il controllo si blocca. Non sono previsti retry o approfondimenti automatici successivi. I processi Git hanno limiti OS locali (file singolo 64 MiB per il fetch, 5 MiB per gli altri processi, CPU 60 s, spazio indirizzi 1 GiB) e timeout applicativo. Il pack singolo è limitato durante la scrittura; la directory degli oggetti è monitorata durante il fetch con budget aggregato 128 MiB. Dopo il fetch vengono verificati anche massimo 50.000 oggetti e 16 pack. Il margine minimo di 256 MiB viene ricontrollato prima del fetch, dopo il fetch e dopo la materializzazione del worktree; se scende sotto soglia, il verifier si blocca senza cleanup o retry automatici. Il subprocess dell'auditor trusted è limitato a CPU 300 s, file singolo 2 MiB e 64 file descriptor; il controllo Git del diff ha limiti più stretti (CPU 30 s, file 1 MiB, 32 descriptor). Su piattaforme non Android entrambi mantengono anche i rispettivi limiti di spazio indirizzi (1 GiB e 512 MiB). Su Android (`sys.platform == "android"`) questi due subprocess non applicano `RLIMIT_AS`: Bionic può abortire durante la mappatura della memoria CFI quando il limite è imposto, come già verificato per il subprocess Git di versione (PR #262). Restano attivi CPU, dimensione file, file descriptor, disabilitazione dei core dump, timeout applicativo e output bounded; l'auditor continua a usare inventario e input strettamente bounded e non esegue codice della PR. L'eccezione è limitata a questi subprocess Android e non modifica i limiti di fetch, gli altri processi o i gate del bridge.

Questi limiti riducono il rischio di consumo accidentale e input patologici, ma non costituiscono una sandbox OS e non chiudono l'egress generale del processo Termux. La fase locale resta subordinata all'accettazione informata del rischio same-UID/egress e ai gate di isolamento previsti. Un superamento dei limiti produce `blocked`: non allargare i budget automaticamente e non riprovare con limiti maggiori.

**Monitoraggio della directory Git — PR #350 e #352 (29 dicembre 2026):** durante il monitoraggio attivo di un fetch/materializzazione Git, il solo `ENOENT` transitorio (callback di `os.walk` o `lstat` di root/entry) viene tollerato. La scansione iniziale e quella finale, dopo la terminazione del processo Git, restano fail-closed per root o entry mancanti; `EACCES` e ogni altro errore continuano a produrre `blocked`. I budget aggregati byte/file e i limiti dei processi sono invariati. PR #350 è integrata al commit `a26982002e60cd7db7f7433dacc345e2ebabe430` (exact-head CI #3831 e post-merge #3832 PASSED); PR #352 è integrata al commit `a6205fc0fe32338f5b6bc1cbd39872492a96bc39` (exact-head #3836 e post-merge #3837 PASSED). La race durante il fetch è una causa plausibile del precedente blocco V1-A, ma non è dimostrata; il comportamento Android/Termux resta NON VERIFICATO.

**Pinning Git locale:** il verifier PR-pinned richiede `~/.config/termoose/trusted-git.json`, schema `TAB-trusted-git-v1`, file `0600` e directory `0700`. I campi sono `executable` (path assoluto canonico del file eseguibile denominato `git`), `sha256` (64 caratteri esadecimali) e `version` (output esatto di `git --version`).

Esempio di struttura con placeholder (non copiare i placeholder come valori):

```json
{
  "schema": "TAB-trusted-git-v1",
  "executable": "<absolute-canonical-git-path>",
  "sha256": "<64-lowercase-hex-characters>",
  "version": "git version <exact-local-version>"
}
```
Il loader controlla proprietà, modalità, link, hash e versione prima di qualsiasi intake o lettura del token. Per le directory antenate del binario Git, il controllo rifiuta sempre il world-write e il group-write quando owner/GID non formano una coppia fidata esatta: `(0,0)`, `(1000,1000)` oppure `(owner_uid, owner_uid)`. Le directory non scrivibili dal gruppo restano ammesse secondo i controlli di owner già previsti. Questa eccezione limitata consente i parent Android `/data` in modalità `0771` senza accettare gruppi arbitrari; la regola è basata sugli UID/GID e non su un rilevamento della piattaforma. Su Linux non Android, `1000:1000` può identificare un gruppo utente ordinario: non va quindi interpretato come una garanzia universale di appartenenza al sistema Android. I controlli sul file eseguibile, sul pin SHA-256 e sulla privacy della configurazione restano invariati (PR #257). Il percorso assoluto verificato viene passato anche al preflight e all'auditor trusted: l'ambiente del processo figlio antepone la directory del binario pin-nato al `PATH` ambientale, così `shutil.which("git")` risolve lo stesso eseguibile per doctor, self-test e audit; non c'è fallback al Git trovato casualmente nell'ambiente. Il file è locale, non viene creato o modificato dal verifier e non è sovrascrivibile da parametri remoti. Per ispezionare il candidato locale senza scrivere configurazioni è disponibile `python -m coordination.worker.trusted_git_probe`: calcola SHA-256 e stampa `written: false` e `provenance_verified: false`; per ottenere la versione esegue il candidato con `git --version`. Su Android (`sys.platform == "android"`), il solo sottoprocesso di verifica versione non applica `RLIMIT_AS`: il linker Bionic può abortire durante la mappatura della memoria CFI (`MapShadow`) quando tale limite è imposto. Restano attivi i limiti CPU (2 s), file (1 MiB), core dump (disabilitati), timeout (5 s), ambiente ridotto e assenza di shell; su piattaforme non Android resta il limite di spazio indirizzi di 256 MiB. La stessa eccezione circoscritta vale per la verifica versione del loader della configurazione trusted; non modifica i limiti dei processi di audit/fetch. Il probe non certifica la provenienza: prima di lanciarlo, il proprietario deve verificare manualmente che il path punti al binario autentico del pacchetto Termux Git. Il probe non può garantire l'assenza di effetti collaterali di un eseguibile non attendibile. Il pin SHA-256 copre soltanto l'eseguibile `git`: non hash-pinna helper esterni (per esempio `git-remote-https`) né librerie dinamiche. La verifica manuale deve quindi coprire il pacchetto Termux Git completo e le sue dipendenze; il pin non attesta l'integrità dell'intero stack. Il percorso e i valori devono essere approvati e predisposti localmente prima della prova; una configurazione mancante o divergente produce `blocked`. Sul dispositivo Termux, il 26 dicembre 2026, la configurazione Trusted Git è stata predisposta e verificata localmente (schema, proprietà, modalità, link, hash e versione). Il probe Trusted Git post-fix ha restituito `status=passed`, `written=false`, `provenance_verified=false`. Il preflight dell'auditor trusted eseguito tramite wrapper isolato ha restituito `status=passed`: doctor e self-test dell'auditor sono completati con exit code 0 e report `passed`; `execution=not-performed`, `network=not-used`, `goose=not-invoked`. Questa evidenza non certifica la provenienza completa del pacchetto Git, degli helper o delle librerie e non costituisce una prova V1-A end-to-end. Il vecchio smoke B2 resta un percorso separato e continua a usare il proprio contratto storico.

**Stato del cluster PR-pinned aggiornato al 28 dicembre 2026:** `pr_cluster_snapshot.py`, `pr_cluster_prepare.py` e `pr_cluster_audit_stage.py` espongono gli stage locali; `pr_cluster_receipt_readback.py` resta un adapter esclusivamente GET anonimo bounded. Il consumer audit-only, l'handoff tipizzato, il lease HOME e il grant persistente con claim monouso sono integrati in main (PR #241, #246 e #251). La PR #251 aggiunge session identity per lease, migrazione fail-closed, preview completa, conferma TTY e outcome ordinati. La PR #253 aggiunge il publisher receipt-only POST-only con grant autonomo, recheck PR/receipt post-claim e read-back GET-only. La PR #306 integra nella CLI V1-A l'invocazione manuale V1-B come opt-in, senza cambiare il default audit-only: richiede fetch anonimo e i due flag publisher accoppiati, poi un secondo grant/preview TTY. Il catalogo contiene quattro ID audit-only più `tab.pr.publish_receipt.v1`; tutti e cinque restano `dispatch_enabled=False`. Il PAT publisher conserva `Issues: write` repository-wide. Il 28 dicembre 2026 sono state completate due prove manuali V1-A + V1-B su Termux: PR fixture #311 (audit `findings`, 3/9) e PR documentale #323 (audit `findings`, 5/9). Ogni prova ha avuto una propria autorizzazione one-shot, una lettura del PAT publisher e un solo POST commento. In entrambi i casi il read-back immediato è risultato `missing`/`IN_DOUBT`; una riconciliazione successiva esclusivamente GET ha trovato la receipt esatta, senza retry. Entrambe le prove hanno usato `--no-report-persistence`, quindi non hanno esercitato R5; il profilo full resta BLOCKED sul runtime Termux corrente (`fs-dir_fd_link: unavailable`) e non è ammesso un fallback rename/overwrite. Entrambe le receipt sono self-reported e non attestano crittograficamente l'esecuzione del dispositivo. La PR #323 è documentale e non soddisfa ancora il requisito di un incarico con modifica di prodotto. Entrambe le autorizzazioni sono consumate; nessun ulteriore uso del PAT è autorizzato.

### Evidenza V1-A + V1-B end-to-end su Termux — 28 dicembre 2026

La prima prova manuale autorizzata è stata completata sulla PR fixture Draft [#311](https://github.com/FrancescoCognome/termoose/pull/311), non destinata al merge:
- Base: `234876d52b7fbe07e646afa2970bca07af6efbc8`.
- Head: `d05ed8d114da14ec2c9c731075436d2f263971f5`.
- Fetch V1-A anonimo; nessuna credenziale READ letta o fornita.
- Prepare: `prepared`; workspace privata e detached sullo SHA esatto; nessun codice della PR eseguito.
- Audit trusted: 9 controlli, 3 finding; stato `findings`, exit code 1, non clean.
- Persistenza report: disabilitata esplicitamente con `--no-report-persistence`; R5 non è stata esercitata.
- Publisher V1-B: dopo grant autonomo, preview TTY e conferma esatta, il PAT publisher è stato letto una volta e un solo POST commento è stato accettato. Il read-back immediato ha restituito `missing`, quindi il consumer ha correttamente restituito `IN_DOUBT` senza retry.
- Riconciliazione successiva: una nuova lettura GET-only dei commenti ha trovato la receipt esatta [#8147416917](https://github.com/FrancescoCognome/termoose/pull/311#issuecomment-8147416917), correlata a request ID `ce2cb43c-6c97-4af5-a2db-c8ea4b887a3f`. Nessun secondo POST e nessun duplicato nella lettura effettuata.
- Nessuna label operation, dequeue/requeue, polling, dispatch o invocazione Goose.

La receipt è `self-reported`: prova il risultato dichiarato dal consumer e la sua presenza su GitHub, non è un'attestazione crittografica del dispositivo. L'autorizzazione D-2 copriva soltanto questa prima prova; una seconda autorizzazione one-shot separata è stata concessa e consumata per la PR #323. Nessuna delle due autorizzazioni consente altri usi del PAT. Il publisher resta default-disabled e tutti gli operation ID restano `dispatch_enabled=False`.

### Seconda prova manuale V1-A + V1-B su PR #323 — 28 dicembre 2026

La seconda prova è stata eseguita sulla PR Draft [#323](https://github.com/FrancescoCognome/termoose/pull/323), una modifica documentale alla roadmap e non un incarico di prodotto:
- Base: `f959345ed123520da1dd5a57f18f34c2e4486686`.
- Head: `49d1959a53e8242774f8d67b58627662f5bc9551`.
- Fetch V1-A anonimo; prepare riuscito su workspace privata detached e SHA esatto; nessun codice PR eseguito.
- Audit trusted: 9 controlli, 5 finding, stato `findings`, exit code 1; non clean. Il triage contestuale degli excerpt non ha identificato credenziali operative nei frammenti esaminati, ma non cambia lo stato dello scanner e non equivale a un audit esaustivo.
- Persistenza report disabilitata con `--no-report-persistence`; R5 non esercitata.
- V1-B ha usato una seconda autorizzazione one-shot autonoma, preview e conferma TTY. Un solo PAT read e un solo POST commento; il read-back immediato è risultato `missing` e il run `IN_DOUBT`. Nessun retry.
- Riconciliazione successiva esclusivamente GET: receipt trovata una sola volta nel commento [#8155445278](https://github.com/FrancescoCognome/termoose/pull/323#issuecomment-8155445278); il digest canonico ricostruito coincide con il preview (`1ce90676c147b6dc028ed4fda3b65a9a3755c5b3d14ae891e267d1260e1cd291`).
- Receipt request `4000f5e3-4669-48f1-97dd-c1a51f97f24a`, receipt `b81b56ed-48fd-4802-96ca-0df00c9b2458`, provenienza `self-reported`. La presenza e il digest del commento sono stati verificati; non è un'attestazione crittografica indipendente del dispositivo o dell'esecuzione.
- Exact-head CI #3610 è PASSED. PR #323 è rimasta aperta, Draft e non mergiata; nessuna label operation, dispatch, polling o Goose.

Questa seconda prova dimostra il percorso manuale sulla revisione esatta, ma non completa ancora il requisito di un incarico con una modifica di prodotto utile. L'autorizzazione one-shot è consumata e non consente ulteriori letture o usi del PAT.

### Terza prova manuale V1-A + V1-B su PR #329 — 28 dicembre 2026

La terza prova è stata eseguita sulla PR Draft [#329](https://github.com/FrancescoCognome/termoose/pull/329), che aggiunge il profilo `extended` opt-in all'auditor e prepara il bundle R3.5.5 senza installarlo:
- Base pin-nata: `200536377dffe04da7ac90b4509a3c0917312515`; head: `792d819035e0d8d03fd0b31e32fe77441b5b2f23`.
- V1-A: fetch anonimo, prepare riuscito su workspace privata detached, identità e SHA corrispondenti; nessun token READ, accesso GitHub dal processo audit o codice PR eseguito.
- Audit trusted: preflight PASSED, 9 controlli, 5 finding `secret-scan`, stato `findings`, exit code 1. I candidati esaminati sono riferimenti/modelli documentali e fixture sintetiche; questa valutazione contestuale non annulla i finding né rende l'audit clean. Il report non è stato persistito.
- V1-B: un grant separato e una sola pubblicazione receipt. Il primo read-back è risultato `missing`, quindi il consumer ha restituito `IN_DOUBT` senza retry. Una riconciliazione successiva esclusivamente GET ha trovato esattamente un commento [#8159890341](https://github.com/FrancescoCognome/termoose/pull/329#issuecomment-8159890341), correlato alla request `d6902868-b9af-440f-85c1-e0ed326aef75` e alla receipt `62cb821f-a9cf-45f8-a0a8-d93d7efbbdca`.
- Provenienza della receipt: `self-reported`; presenza e correlazione del commento verificate, ma nessuna attestazione crittografica indipendente del dispositivo.
- Il publisher resta default-disabled e non-dispatchable. La singola autorizzazione è consumata; non sono autorizzati ulteriori PAT read/POST. Nessuna label operation, dequeue/requeue, polling, dispatch, Goose o esecuzione codice PR.
- Al momento della prova #329 il bundle R3.5.5 era soltanto PREPARED nel repository; la PR resta Draft/non merged perché l'audit ha findings. Successivamente, il 28 dicembre 2026, R3.5.5 è stato installato su Termux in modalità audit-only: doctor e self-test hanno restituito `passed`; non è stata effettuata un'attivazione generale. R3.5.4 è stato mantenuto. La PR #336 ha aggiunto R3.5.5 alla allowlist del verifier legacy senza cambiarne il default R3.5.4. La PR #339 usa il bundle R3.5.5 nel proprio harness temporaneo, ma la relativa CI Linux non sostituisce una nuova verifica runtime Termux.

La prova aggiunge un terzo round-trip manuale PR-pinned e conferma il comportamento di non-retry con riconciliazione GET-only. Non dimostra polling/dispatch automatico, esecuzione di codice PR, attestazione hardware o isolamento OS.

### Evidenza V1-A end-to-end su Termux — 27 dicembre 2026

La prova manuale autorizzata è stata completata sulla PR draft [#297](https://github.com/FrancescoCognome/termoose/pull/297), base `2a90a07422d3f1c825bfce58bbe034c79f58fec9`, head `137bac1e2c191d40845b62bd062a96b51b1bdc25`. Il fetch è stato anonimo: nessun token è stato letto o passato.

- Prepare: `prepared`; repository e PR corretti; workspace privata e detached; HEAD coincideva con lo SHA head atteso; preflight auditor superato.
- Audit: auditor trusted effettivamente invocato; identità pin-nata coerente; 9 controlli, 3 findings; esito `findings`, exit code 1. **Non è un audit clean né PASSED.**
- Receipt: completata e self-reported, non pubblicata. Nessuna chiamata GitHub dal processo audit, nessuna mutazione della workspace, nessuna operazione label o pubblicazione.
- Dispatch: nessuno; polling non avviato; Goose non invocato; codice della PR non eseguito.

La receipt sanitizzata espone conteggi e stato, non i dettagli dei singoli findings. Il report completo, quando conservato, resta separato dalla receipt e non viene pubblicato da questo percorso. La persistenza privata R5 salva il report redatto soltanto dopo la validazione dell'identità pinned e dell'exit code, quindi verifica il read-back del contenuto senza esporre path locali.

### Profili di persistenza del report

R5 è il profilo predefinito: richiede doctor e self-test `full`, usa lo store privato e verifica il read-back. Il flag locale `--no-report-persistence` seleziona invece il percorso senza persistenza: il preflight usa doctor e self-test `audit-only`, mentre l'audit vero e proprio resta il normale audit trusted read-only con verifiche di identità pinned. Non legge né scrive il report store e non restituisce un `report_id`. La scelta è inclusa nel component digest e nella preview del grant; non è un parametro della request GitHub. I profili sono espliciti e non esiste fallback automatico. Se la piattaforma non supporta la primitiva atomica richiesta da R5, il profilo full deve bloccarsi: non è ammesso sostituirla con una scrittura che possa sovrascrivere un report esistente.

Questa prova verifica il ciclo manuale PR-pinned anonimo prepare → audit trusted → receipt locale su Termux. Non verifica crash/power-loss, suspend/resume, concorrenza multiprocesso, recovery dopo interruzione, persistenza R5, pubblicazione o attivazione di polling/dispatch/Goose. La PR #297 resta Draft e non destinata al merge: è un fixture documentale, non una modifica da integrare.

### Diagnostica del consumer V1-A

La PR #288 è integrata in main (merge `d0bf42d22e96a6bc17fb0f7836e0c7e424b71171`; CI exact-head #3439 e post-merge #3440 **PASSED**). Per eccezioni inattese, il consumer restituisce un'etichetta statica della fase — ad esempio acquisizione/validazione del lease, inizializzazione/recovery del ledger, preflight GitHub, grant, prepare, audit o costruzione della receipt — senza esporre testo arbitrario dell'eccezione, percorsi locali o credenziali. Il test di regressione simula un errore durante l'inizializzazione del ledger e verifica che la sola etichetta venga restituita.

Su Termux è stato inoltre superato un test isolato su copia SQLite: backup coerente, inizializzazione e recovery PASSED sotto lease autentico, integrità `ok`, schema v2 e tabelle di stato invariate; la HOME temporanea è stata rimossa. Il ledger originale non è stato scritto. Questa prova isolata resta distinta dalla verifica end-to-end V1-A, completata successivamente il 27 dicembre 2026 sulla PR #297.

## V1-A — modalità di fetch della CLI locale

La CLI `python -m coordination.worker.pr_cluster_audit_cli` richiede esattamente una modalità esplicita:

- `--token-file <path-assoluto>`: percorso autenticato preesistente; il token READ viene letto soltanto dopo preflight, conferma locale e claim, usato solo per il fetch Git e scartato.
- `--anonymous-fetch`: modalità opt-in per il repository pubblico allowlisted. Non legge file di token, non invia credenziali e non effettua fallback autenticato. Se il repository non è più pubblicamente fetchabile, il fetch si blocca.
- `--no-report-persistence`: opt-in locale separato per eseguire il trusted audit senza salvare il report completo. Usa self-test `audit-only`, non accede al report store e non produce un report ID. Il default, senza flag, resta la persistenza privata R5.

Le modalità fetch e persistenza sono indipendenti. Entrambe le scelte sono visualizzate nella preview e legate al digest del grant; la request GitHub non può modificarle. Pinning PR/base/head, tree bounded, trusted Git, grant locale monouso, workspace privata detached e audit read-only restano invariati. Questi due flag non abilitano pubblicazione; la sola via V1-B è l'opt-in separato descritto nella sezione successiva. Nessun flag aggiunge label lifecycle, polling, dispatch o esecuzione di codice PR.

Esempio anonimo con placeholder da sostituire soltanto dopo il preflight live:
```bash
python -m coordination.worker.pr_cluster_audit_cli \
  --repository FrancescoCognome/termoose \
  --pr-number N \
  --expected-head-ref BRANCH \
  --expected-base-sha BASE_SHA \
  --expected-head-sha HEAD_SHA \
  --anonymous-fetch
```

La modalità anonima è stata verificata end-to-end su Termux il 27 dicembre 2026 con una nuova preview e conferma TTY; i dettagli e i limiti dell'evidenza sono registrati nella sezione dedicata sopra.

**Limiti ancora aperti:** retention massima dei worktree; verifica Termux di crash/power-loss, suspend/resume, concorrenza multiprocesso e recovery end-to-end; verifica Termux del profilo R5 full/private. Le prove live V1-B sulle PR #311 e #323 sono entrambe concluse e riconciliate; ciascuna ha usato un grant locale e conferma TTY autonomi. Non modificano la policy default-disabled e non autorizzano ulteriori usi del PAT. La PR #251 ha chiuso i finding statici su session identity e preview, ma non equivale a verifica runtime su Termux. La PR #253 implementa il publisher receipt-only con test mock/offline; la PR #306 lo collega alla CLI V1-A. Il vecchio percorso V1 `GitHubPrReportPublisher` continua a combinare la pubblicazione del commento e la DELETE di `tab:ready`; la riconciliazione dopo una DELETE ambigua è limitata a GET e non riaccoda automaticamente su head race. La separazione completa delle capability mutative resta tracciata nell'issue [#249](https://github.com/FrancescoCognome/termoose/issues/249). Il PAT con permesso repo-wide `Issues: write` non viene ristretto dal codice; è stato letto una volta per ciascuna delle due prove autorizzate (#311 e #323) e non è autorizzato per ulteriori usi. I controlli OS descritti sono limiti di processo, non una sandbox né un egress firewall.

## Marker e recupero — procedura legacy

Questa procedura descrive il vecchio verifier CLI e il suo marker one-shot; non è il lifecycle del nuovo ledger grant introdotto dalla PR #246. Per il grant persistente usare `docs/TAB/GRANT_PROTOCOL.md`: la recovery dei run abbandonati avviene soltanto sotto il lock HOME esclusivo e non riapre né ripete stage.

## Acquisizione sorgenti esterni — Mercury Agent

La PR #327 è stata integrata con squash merge `200536377dffe04da7ac90b4509a3c0917312515`; aggiunge un percorso distinto dal consumer PR-pinned: tab.source.acquire.v1 acquisisce esclusivamente il target locale Mercury Agent v1.5.7, con tag object, commit e tree SHA fissati. La CLI richiede foreground TTY e conferma esatta; prima della claim effettua un GitHub API GET anonimo, senza proxy o redirect, per verificare repository ID e stato pubblico; il Git executable deve superare il trusted pin già installato. Il sorgente viene materializzato in una directory HOME privata con file 0600 non eseguibili; ogni blob è verificato anche con il calcolo SHA-1 Git indipendente. Sono applicati budget per file, tree, path, pack, CPU, timeout e spazio libero; symlink, submodule e path non sicuri bloccano l'operazione.

La capability non è grantable nel ledger PR, non è dispatchable e non è invocabile da richieste remote. Non legge token, non muta GitHub, non installa o avvia Mercury e non esegue script, hook, build o codice scaricato. Il tag v1.5.7 risulta unsigned: il pin SHA locale protegge da spostamenti del tag, ma non sostituisce una firma verificata. In caso di interruzione la staging claim resta e impedisce replay automatici. La prova su Termux è stata completata il 28 dicembre 2026: acquisizione `completed`, 2.694 file e 63.278.030 byte, identità di repository/tag/commit/tree verificata, zero symlink e zero file eseguibili; nessuna credenziale, esecuzione o mutazione GitHub. Mercury non è stato installato o avviato. Il tag è unsigned e il pin non autentica l'autore. Dettagli in [SOURCE_ACQUISITION.md](SOURCE_ACQUISITION.md).

## Limiti

Il lock coordina soltanto processi sullo stesso HOME; non esiste lock distribuito o garanzia exactly-once tra dispositivi. Nessun polling, webhook, timer, dispatch generale, esecuzione di codice PR arbitrario o Goose automatico è attivo. CI Linux/offline non certifica Termux, isolamento OS o egress.

## Stato del grant locale

Il consumer audit-only usa la conferma session-bound della PR #251: preview completa, neutralizzazione controlli/bidi, TTY obbligatorio, `CONFERMA` esatto e ordine prepare → audit. Il publisher `publish_receipt_only()` usa un grant autonomo per il solo operation ID `tab.pr.publish_receipt.v1`; la policy locale deve dichiarare sia `allow_receipt_post=True` sia l'accettazione del rischio repo-wide `Issues: write`. I consumer restano API locali, non dispatcher; la CLI V1-A può invocare V1-B soltanto con i flag espliciti descritti sotto. Il publisher resta default-disabled e non-dispatchable; il 28 dicembre è stato usato due volte, ciascuna con grant/preview/conferma TTY autonomi e autorizzazione one-shot separata, sulle PR #311 e #323. Nessun polling, dispatch remoto, operazione label o attivazione Termux è abilitato.

## V1-B — invocazione manuale receipt-only dalla CLI V1-A

La CLI `pr_cluster_audit_cli.py` mantiene il percorso V1-A audit-only come default. La pubblicazione è un opt-in separato, disponibile soltanto con `--anonymous-fetch`, `--publish-receipt` e `--accept-repo-wide-issues-write`. I due flag di pubblicazione devono essere presenti insieme; l'accettazione è per la singola invocazione e non modifica i permessi GitHub del token.

Sequenza: V1-A completa prepare e audit trusted; solo se restituisce una receipt `completed`, la CLI invoca `publish_receipt_only()` con un nuovo grant autonomo, preview TTY e conferma esatta `CONFERMA`. Il publisher usa client anonimi distinti per snapshot e read-back, legge il PAT publisher soltanto dopo claim durevole e preflight post-claim, invia al massimo un commento receipt e verifica il read-back. Nessun retry, redirect, label operation, dequeue/requeue o uso del publisher se l'audit non è completato. Un risultato ambiguo resta `IN_DOUBT`.

Il PAT richiede `Issues: write` repository-wide: il codice restringe la singola operazione all'endpoint commenti della PR selezionata, ma non restringe lo scope GitHub del token. Le receipt sono self-reported, non attestazioni crittografiche del dispositivo. L'integrazione CLI è sottoposta a CI mock/offline; il 28 dicembre è stata verificata live su Termux due volte, sulle PR #311 e #323, con una pubblicazione ciascuna e successiva riconciliazione GET-only. Nessun ulteriore uso del PAT è autorizzato.


## Task inbox — poll-once anonimo e read-only

Il task orchestrator Git-only esistente è distinto dal consumer PR-pinned. Per verificare l'intake senza leggere credenziali Git si può usare, in modo esplicito, `orchestrator_cli poll-once --anonymous-fetch`. La modalità è opt-in e limitata al remote HTTPS canonico pubblico `https://github.com/FrancescoCognome/termoose.git` e al ref `main`; disabilita SSH agent, credential helper, header HTTP, netrc, cookie, client certificate, proxy e redirect. Non è combinabile con `--prepare-task-id`. Accetta esclusivamente il clone shallow temporaneo privato `$HOME/.cache/segretar-tab-pollonce.*` (directory posseduta dall'utente, senza permessi per gruppo/altri, `.git` locale e ref `main`). Prima del fetch verifica remote e pushurl e sostituisce atomicamente soltanto il file `.git/config` di quel clone con una configurazione minima che contiene il remote pubblico canonico. In questo modo vengono rimossi anche eventuali helper, header, certificati client, CA bundle, cookie, proxy e include locali ostili; un checkout persistente, un clone non shallow o un remote differente viene rifiutato senza modificarlo.

Il comando esegue un solo fetch Git bounded, aggiorna soltanto metadati Git locali (`FETCH_HEAD`, il ref locale `refs/remotes/origin/main` e object database; il lock è temporaneo), legge e valida l'inbox e valuta ogni task contro la policy locale. Non crea claim, workspace, branch o PR; non esegue controlli sui file del task, non pubblica, non usa publisher e non invoca Goose. La modalità autenticata esistente resta invariata e continua a essere il default per gli altri comandi.

Esempio Termux: crea un clone shallow temporaneo, usa il remote pubblico senza credenziali e rimuove il clone all'uscita. Il codice eseguito è quello fidato di `main`; nessun codice task/PR viene eseguito.

```bash
(
tmpdir="$(mktemp -d "$HOME/.cache/segretar-tab-pollonce.XXXXXX")" &&
trap 'cd "$HOME" && rm -rf -- "$tmpdir"' EXIT &&
env -i PATH="$PATH" HOME="$HOME" PREFIX="$PREFIX" TMPDIR="${TMPDIR:-$HOME/.cache}" LD_PRELOAD="${LD_PRELOAD:-}" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" ANDROID_DATA="${ANDROID_DATA:-}" ANDROID_ROOT="${ANDROID_ROOT:-}" LANG="${LANG:-C}" LC_ALL="${LC_ALL:-}" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL=https GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=false git \
  -c credential.helper= \
  -c http.extraHeader= \
  -c http.proxy= \
  -c http.sslVerify=true \
  -c http.followRedirects=false \
  -c http.netrc=false \
  -c http.cookieFile= \
  -c http.sslKey= \
  -c http.sslCAPath= \
  -c credential.interactive=false \
  clone --depth=1 --single-branch --branch main --no-tags --no-recurse-submodules \
  https://github.com/FrancescoCognome/termoose.git "$tmpdir" &&
cd "$tmpdir" &&
python -m coordination.worker.orchestrator_cli --repo "$tmpdir" --policy "/percorso/privato/tab-policy.json" \
  poll-once --anonymous-fetch --budget-seconds 120 --git-timeout-seconds 15 --max-tasks 100
)
```

Output atteso se l'inbox è vuota: `status=no-pending-tasks`, `claim=not-attempted`, `authentication=anonymous`, `credential_sources=disabled`, `execution=not-performed`, `goose=not-invoked`. Se l'inbox contiene task, vengono mostrati soltanto metadati minimizzati e la valutazione di policy; nessun task viene selezionato automaticamente. **Verifica Termux — 28 dicembre 2026: PASSED** con la CLI dalla head PR #320 `5b72fe9326dc7844000b69b500855d37d13a3d45` e clone dati shallow separato sul base `ee73e25fefd659982e2dc680e78c3b165c62d9b2`; output `no-pending-tasks`, zero task, credenziali disabilitate, claim/prepare/execution/publication non eseguiti e cleanup completato. CI exact-head #3597 e post-merge #3598 PASSED. Non aggiungere `--prepare-task-id`, non usare `poll-bounded` e non modificare il remote per aggirare il pin.

## Scoperta anonima one-shot di una PR candidata

La modalità `--discover-ready --anonymous-fetch` della CLI V1-A consente di ricavare localmente i pin di una singola PR candidata, evitando la copia manuale di numero PR e SHA. Usa GitHub REST anonimo GET-only, rilegge ogni candidato e accetta soltanto una singola PR draft dello stesso repository numerico, con base `main`, branch head allowlisted e SHA completi. La ricerca è limitata a quattro candidati: risultati incompleti, ambigui o assenti bloccano la selezione. Il numero PR, il branch e gli SHA selezionati vengono fissati nella request e ricontrollati dal successivo preflight pinned.

La label `tab:ready` è soltanto un filtro, non un'autorizzazione. Il grant session-bound e la conferma TTY locale restano obbligatori. Per default il flusso non legge credenziali e non pubblica; il publisher è invocabile soltanto con entrambi i flag `--publish-receipt --accept-repo-wide-issues-write`, dopo audit completato, e richiede credenziali locali separate, una seconda preview e un secondo grant TTY. Il contratto consente un solo POST di commento e read-back GET-only, senza modifiche alle label.

La discovery è foreground e one-shot: non avvia polling persistente, scheduler, dispatch automatico o esecuzione di codice PR. Il percorso esplicito PR-pinned resta disponibile e invariato.
## Verifica V1-A su Termux con HOME temporanea

Per verificare la CLI senza riutilizzare il ledger, la workspace o le credenziali del HOME operativo è disponibile:

`python -B -m coordination.worker.termux_v1a_temp_home_smoke`

Il comando è fissato alla fixture Draft PR #311 e ai suoi SHA completi documentati nel modulo. Richiede Termux in foreground e conferma TTY locale. Crea una HOME privata temporanea, copiandovi esclusivamente il bundle auditor R3.5.5 già installato e il file locale Trusted Git; non copia token. Reindirizza TMPDIR e le directory XDG nella HOME temporanea, disabilita la scrittura di bytecode nel checkout e passa al processo figlio una allowlist minima di variabili Termux, senza token, chiavi, URI/DSN, proxy, percorsi Python personalizzati, override CA o configurazioni Git globali (la prova usa quindi rete diretta e trust store della piattaforma); poi invoca la CLI con `--anonymous-fetch --no-report-persistence`.

Il percorso esegue soltanto GET anonimi GitHub e fetch Git anonimo, prepare pinned e audit trusted. Non legge READ/PUBLISHER, non pubblica receipt, non modifica label, non esegue codice della PR, non avvia task/Goose e non abilita dispatch o polling. Il grant resta subordinato alla preview e alla conferma TTY della CLI.

La HOME temporanea viene eliminata soltanto se la CLI termina con esito `completed` (anche quando l'audit segnala `findings`). Se il comando è bloccato, interrotto o termina con esito incerto, la HOME viene conservata per ispezione e **non va ripetuto automaticamente**. Il test non modifica app, configurazioni o installazioni Termux permanenti. L'esito è una verifica manuale del dispositivo, distinta dalla CI Linux.

Prima di avviare la CLI, il wrapper crea una receipt diagnostica locale e minimale in `~/.local/state/termoose/tab-v1a-smoke-receipts/`, con directory `0700` e file `0600`. La creazione iniziale usa `O_CREAT | O_EXCL` (e `O_NOFOLLOW` quando disponibile): il file non può sovrascrivere un identificativo esistente né seguire un symlink. Il wrapper scrive e sincronizza il file, poi sincronizza la directory; soltanto dopo il completamento di questi passaggi invoca la CLI. Se il processo si interrompe durante la scrittura iniziale può restare un file parziale, ma la CLI non è ancora partita: quel residuo non prova l'avvio dell'audit e va trattato come blocco, senza retry automatico. Gli errori gestibili rimuovono il file parziale verificando l'identità dell'inode; se la pulizia non è confermabile, il wrapper resta bloccato e il residuo va ispezionato manualmente. Gli aggiornamenti successivi della receipt mantengono il percorso temporaneo seguito da `os.replace`, con `fsync` del file e della directory. La receipt contiene solo identificativo casuale del tentativo, fixture/SHA, versione auditor, stato ed esiti/tempi; non contiene token, output grezzo o percorsi temporanei. `in_progress` lasciato da una terminazione improvvisa dopo l'avvio del child deve essere trattato come **IN_DOUBT**. Lo stato `completed` viene scritto soltanto dopo exit code `0` della CLI e cleanup verificato della HOME temporanea. Se la scrittura o il `fsync` finale non può essere confermato, l'esito complessivo deve essere trattato come **IN_DOUBT**, anche se il file visibile può già contenere stato `completed`: in quel caso conta l'esito comunicato dal wrapper, non il solo contenuto visibile. La receipt è evidenza diagnostica locale: non concede grant, non prova autenticità remota e non abilita recovery o retry.

## Handoff locale task pipeline → PR-cluster V1-A

**Stato della tranche:** adapter e CLI locale manuale integrati in `main` tramite PR #342 e #343 (merge commit `00e75882a824a7c0a7aac0970df0685440a6b6da`); CI exact-head e post-merge PASSED (28 test documentali, 111 router, 1036 TAB). Il runtime Termux della nuova CLI resta NON VERIFICATO; nessun gate operativo viene aperto.

Il task pipeline esistente resta separato: `prepare_task()` crea il claim e la workspace privata; un workflow locale trusted deve applicare le modifiche previste e `check_prepared_task()` deve registrare `checks-passed`. `publish_prepared_task()` rilegge policy, task, commit, manifest e diff, ripete i controlli statici e crea un branch snapshot e una Draft PR soltanto se il diff non è vuoto e rientra nello scope. La CLI di handoff parte da questo stato già preparato e modificato: non richiama `run_task_once()` e non crea una workspace nuova e vuota. Il nuovo `audit_published_task_pr_once()` in `pr_task_audit_adapter.py` accetta il risultato del publisher e lo collega al consumer PR-cluster V1-A già implementato.

L'adapter applica questi controlli prima del consumer:

- risultato publisher `published / draft-pr-created`, Goose non invocato, execution non eseguita e polling non avviato;
- task ID e branch esatti `agent/goose/<task-id>`, commit SHA completi e URL HTTPS canonico della PR nel repository allowlisted;
- nuova GET anonima della PR: stesso repository numerico, PR open/draft, base `main`, branch, base SHA e head SHA esattamente corrispondenti al risultato locale;
- request v1 costruita localmente e validata contro lo schema canonico.

Dopo questi controlli viene chiamato il consumer V1-A esistente con fetch anonimo, `token_file=None` e `report_persistence=disabled`. Il consumer ripete il proprio preflight PR-pinned e mantiene preview TTY, conferma esatta, HOME lease, grant persistente e claim monouso. Non viene invocato il publisher V1-B: nessun PAT publisher, POST receipt o read-back di pubblicazione è coinvolto.

Il prefisso `agent/goose/` è ammesso per il percorso PR-pinned esplicito, nel prepare, nell'handoff e nello schema request. La discovery anonima `tab:ready` non viene allargata: resta con la precedente allowlist e non seleziona automaticamente task PR. Il nome del branch non apre il gate Goose e non implica esecuzione.

### Preparazione della workspace prima dell'handoff

La CLI di handoff non crea né modifica il contenuto della workspace. Il percorso locale è composto da tre passaggi distinti:

1. `orchestrator_cli prepare TASK-ID` acquisisce il task secondo LocalPolicy e crea la workspace privata; l'output identifica il percorso locale.
2. Un workflow locale trusted applica nella workspace le modifiche previste. Non modificare il checkout principale e non usare shell/task code provenienti dalla richiesta remota.
3. `orchestrator_cli check TASK-ID` ripete i controlli trusted e registra `checks-passed`. Solo allora è ammessa la CLI di handoff, che ripete comunque i controlli nel publisher prima del push.

Esempio dei comandi, con gli stessi percorsi locali fidati:

```bash
python -m coordination.worker.orchestrator_cli --repo "/percorso/checkout/termoose" --policy "/percorso/privato/tab-policy.json" prepare TAB-YYYYMMDD-NNN
python -m coordination.worker.orchestrator_cli --repo "/percorso/checkout/termoose" --policy "/percorso/privato/tab-policy.json" check TAB-YYYYMMDD-NNN
```

Questi due comandi non eseguono il task né Goose. La fase che modifica la workspace deve essere un'attività locale separata e trusted; senza modifiche, il publisher rifiuta il diff vuoto.

### CLI foreground one-shot

La CLI `coordination.worker.task_pr_audit_cli` pubblica un task già preparato, modificato e controllato (`checks-passed`), quindi collega la Draft PR al consumer V1-A. Non esegue `run_task_once()` perché quello crea una workspace nuova dal base e non contiene le modifiche del task; non crea un nuovo claim. `publish_prepared_task()` ripete i controlli trusted e richiede `required_base_ref=main` prima di qualsiasi push. La CLI richiede task ID esatto, stdin/stdout TTY, flag `--publish-draft`, policy locale `allow_publication=true` e `allow_goose_execution=false`. Dopo la pubblicazione l'adapter rilegge i pin e invoca V1-A con grant locale. Il remote Git è vincolato all'URL HTTPS canonico e ogni comando `gh` usa `--repo FrancescoCognome/termoose` esplicito.

```bash
python -m coordination.worker.task_pr_audit_cli \
  --repo "/percorso/checkout/termoose" \
  --policy "/percorso/privato/tab-policy.json" \
  --publish-draft \
  TAB-YYYYMMDD-NNN
```

La versione auditor predefinita della CLI è R3.5.5; è possibile selezionare soltanto le versioni già allowlisted. La CLI non accetta script, argv, path remoti, operation ID o parametri di esecuzione. Non legge PAT READ/PUBLISHER; il publisher task usa il Git/gh locale già configurato, mentre V1-A usa esclusivamente GET anonimi e fetch Git anonimo. Il consumer richiede la preview e conferma TTY esatta.

**Limiti:** questa è una coordinazione locale foreground, non un dispatcher remoto. Il flusso può creare claim/branch/Draft PR prima che l'audit termini; se una fase successiva è blocked o IN_DOUBT non elimina automaticamente le risorse e non ripete la fase. Il risultato è sanitizzato e non contiene i path dei report locali. Non pubblica receipt, non modifica label, non avvia polling/webhook/dispatch e non invoca Goose. L'adapter e la CLI sono IMPLEMENTATI in `main` tramite PR #342/#343 e le CI exact-head/post-merge sono PASSED; l'esecuzione su Termux con una workspace task reale già modificata e `checks-passed` resta NON VERIFICATA. La CI mock/offline non certifica Android. La receipt resta self-reported.
