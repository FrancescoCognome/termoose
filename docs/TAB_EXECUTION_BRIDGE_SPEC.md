# TAB — contratto minimo del bridge GitHub–Termux

**Stato:** proposta tecnica ridotta; non adottata, non implementata e non autorizzativa.  
**Data:** 18 dicembre 2026.  
**Ambito:** primo round-trip manuale GitHub → Termux → GitHub, inizialmente read-only.

**Riferimenti:** D-028, D-029, D-031 e D-032 in `docs/DECISIONS.md`; `docs/ROADMAP.md`; `docs/TAB_EXECUTION_TRUST_MODEL.md`. D-030 e `docs/THREAT_MODEL.md` sono nella PR #176 e diventano riferimenti applicabili dopo la sua integrazione.

## 1. Decisione e perimetro

Il primo incremento usa un contratto fisso e minimale. La PR draft selezionata e i suoi metadati GitHub identificano il lavoro; il worker locale risolve l'operazione attraverso un registry trusted e applica la propria policy. **Non viene introdotto un manifest JSON remoto versionato.**

Il primo round-trip:
- è avviato manualmente, in foreground, su un solo dispositivo;
- verifica repository, PR, base e head SHA e recupera esclusivamente il commit esatto;
- esegue un'operazione read-only locale già registrata, trattando il contenuto PR come dati;
- produce una receipt minimizzata riferita agli SHA verificati;
- non esegue codice, test, build o script arbitrari della PR.

**Eccezione separata D-029:** resta approvata soltanto l'esecuzione manuale one-shot dei byte esatti `tests/bridge_smoke/smoke.py`, verificati tramite il blob SHA approvato localmente, per produrre la receipt fixed-purpose. Questa eccezione non amplia il registry generale e non autorizza altri file, codice PR, test o build. Il relativo comando e lifecycle sono descritti separatamente; non vanno confusi con il primo round-trip read-only qui definito.

La receipt GitHub è una scrittura separata, affidata al publisher e subordinata al relativo gate. Read-only descrive l'operazione sul contenuto del repository, non la pubblicazione della receipt.

## 2. Contratto fisso

L'identità del lavoro comprende almeno:
- repository ID e nome completo;
- numero PR e repository di origine della head;
- base ref e base SHA;
- head ref e head SHA.

Il worker verifica che:
1. il repository coincida con la allowlist locale;
2. la PR sia aperta e draft;
3. repository head, base e SHA rispettino la policy locale;
4. il commit recuperato corrisponda esattamente all'head SHA acquisito;
5. una nuova lettura prima dell'avvio confermi che identità e riferimenti non siano cambiati.

Il comando locale seleziona l'operazione consentita. ID, versione e parametri sono definiti dal registry e validati localmente. Metadati, label, titolo e body della PR sono input non attendibili: non possono introdurre istruzioni operative.

Sono vietati comandi o script remoti, shell, argv, interpreter, URL, environment, working directory, percorsi, eseguibili, token e selezione dinamica di handler. Nessun campo remoto può modificare LocalPolicy, registry o gate.

Un manifest, uno schema remoto e il relativo versionamento potranno essere valutati soltanto quando più operazioni o un innesco remoto li renderanno necessari, con una nuova decisione e revisione del contratto.

## 3. Confini di fiducia e capability

- **GitHub:** trasporta commit, PR e receipt; non è autorità della policy locale.
- **Worker/dispatcher locale:** codice trusted, installato separatamente dal contenuto PR.
- **LocalPolicy e registry:** definiscono repository, operazioni, parametri, limiti e capability ammesse; prevalgono sempre sulla richiesta.
- **Auditor:** tratta il tree del commit esatto come dati; non importa né esegue moduli della PR.
- **Publisher:** componente separato che riceve soltanto una receipt già validata.

La capability effettiva è l'intersezione tra operazione richiesta localmente, registry, policy, gate corrente e autorizzazione one-shot. Se un requisito manca o è ambiguo, il worker si arresta.

Worktree, ambiente Python ridotto, process group e policy applicative non sono sandbox OS. Un processo con lo stesso UID Termux può conservare accesso alle risorse dell'utente; l'egress non è confinato senza un controllo OS verificato. Il flusso read-only evita questo rischio non eseguendo codice PR arbitrario. L'eccezione D-029 resta limitata ai byte fissi già approvati e non dimostra isolamento OS.

## 4. Sequenza one-shot ed evidenze

Sequenza prevista:
1. selezione manuale della PR;
2. lettura e verifica dell'identità composta;
3. acquisizione del commit esatto e controllo dello SHA;
4. verifica locale di policy, registry, risorse e lock;
5. esecuzione dell'unico handler read-only autorizzato;
6. costruzione e verifica locale della receipt;
7. eventuale pubblicazione tramite il publisher, solo dopo il gate dedicato.

Un drift di repository, PR, base o head prima dell'esecuzione blocca il lavoro. Un drift prima della pubblicazione impedisce di presentare il risultato come riferito alla revisione corrente.

La receipt registra almeno repository, PR, base/head SHA, operazione e versione, versione worker/registry/policy, orari, risultato, finding, verifiche eseguite e non eseguite e digest del report. Distingue `requested`, `authorized`, `started`, `completed`, `verified` e `published`: un exit code zero non dimostra da solo la verifica.

Non pubblicare token, variabili d'ambiente, HOME o percorsi personali, hostname, dati personali, log grezzi, stack trace non redatti o contenuto integrale del task.

## 5. Credenziali e publisher — D-032

Sono previsti due fine-grained PAT distinti, entrambi limitati al solo repository e con scadenza esplicita:

| Token | Permessi |
|---|---|
| Read/fetch | `Metadata: read`, `Contents: read`, `Pull requests: read` |
| Publisher | `Metadata: read`, `Pull requests: read`, `Issues: write` |

Il publisher non riceve `Contents: write`, `Actions: write`, `Administration`, `Workflows` o `Pull requests: write`. Il read/fetch PAT non scrive. Il publisher PAT non viene passato a fetch, auditor, test/build o processi figli; i processi che eseguono contenuto PR non ricevono alcun token.

**Limite:** `Issues: write` è un permesso a livello repository, non un'ACL per singoli endpoint. La restrizione a commenti e label previsti è applicativa: il publisher trusted deve usare un'allowlist interna di metodi e percorsi, coperta da test. Non è una limitazione crittografica del PAT. La candidata #181 implementa questa allowlist per i percorsi e payload necessari; finché resta non integrata, non va considerata una garanzia già presente in `main`.

La validità formale del token non dimostra i permessi effettivi. Prima di dichiarare verificata la pubblicazione live è necessaria una prova separata su PR sintetica: letture richieste, un solo commento redatto, gestione della sola label prevista e read-back. Un errore di autorizzazione blocca il flusso; niente retry cieco o ampliamento automatico. Questa prova muta GitHub e richiede autorizzazione puntuale del proprietario.

## 6. Lifecycle di `tab:ready`

La label è un segnale operativo, non un lock distribuito né un'autorizzazione.

La PR #179 propone che lo smoke rimuova `tab:ready` soltanto dopo la verifica della receipt. Un errore di cleanup deve essere riportato separatamente e non annullare una receipt già verificata. Se i riferimenti cambiano prima della DELETE, il cleanup non deve mutare la label. Se il cambio head viene rilevato dopo la DELETE, il riaccodamento è ammesso soltanto dopo una nuova lettura che confermi la stessa PR, ancora aperta e draft, sullo stesso repository e sulla stessa base, con il solo head SHA cambiato. Ogni altro drift blocca il riaccodamento. La sequenza GET→POST non è atomica: una mutazione concorrente dopo la lettura di eleggibilità resta una race residua; il cleanup non è un lock distribuito né garantisce exactly-once.

Questo lifecycle è stato portato in una PR candidata di consolidamento #181 su `main`, che combina lock/marker di #174 e cleanup di #179. La #181 è ancora in review e non è integrata; le PR sorgente #174 e #179 non devono essere unite separatamente.

## 7. Errori, concorrenza e recovery

Il comportamento è fail-closed per identità non valida, policy negata, SHA discordanti, drift, timeout, output oltre limite, journal incoerente, credenziali mancanti o permessi insufficienti.

Dopo un effetto iniziato con esito incerto non si ripete automaticamente l'operazione: prima occorre una riconciliazione che dimostri l'esito. Marker persistenti e lock locali proteggono soltanto processi che condividono lo stesso HOME. Non esiste garanzia exactly-once tra dispositivi; il primo alpha ammette un solo dispositivo runner.

Un errore nella rimozione della label non trasforma in fallita una receipt già verificata. Un errore di pubblicazione non deve essere presentato come successo: il publisher effettua read-back e lascia l'esito incerto se non può provarlo.

## 8. Gate e criteri di accettazione

1. **Documentazione:** contratto e decisioni coerenti; manifest e catalogo aggiornati sulla base effettiva; CI verde sulla head esatta.
2. **Offline:** test di identità/SHA, drift, policy, lock/marker, receipt, redazione, publisher allowlist e lifecycle label; nessuna chiamata live implicita.
3. **Dispositivo:** solo dopo autorizzazione esplicita, verifica read-only del worker installato e pin, comando manuale foreground, PR sintetica e un solo dispositivo. Il read PAT è provisionato dall'utente, mai condiviso in chat.
4. **Publisher:** prova controllata separata, dopo autorizzazione puntuale, con read-back e permessi effettivi verificati.
5. **Fasi successive:** test/build del codice PR, polling, dispatch automatico, mutazioni locali, upload di artefatti e Goose richiedono decisioni, capability e gate distinti.

La CI Linux e i test mock non dimostrano compatibilità Termux, isolamento OS, egress o funzionamento live del bridge.

## 9. Stato effettivo

Questa specifica è una proposta ridotta, non un'implementazione. D-031 e D-032 sono decisioni registrate, ma non autorizzano provisioning dei PAT o prova mutante. La PR #181 è la candidata di consolidamento di #174 e #179, ancora in review e non integrata; le PR sorgente restano aperte. La PR #187 è la dipendenza documentale sul threat model/error containment, ancora non integrata. Non sono autorizzati polling, dispatch, test/build automatici, Goose o modifiche al dispositivo.
