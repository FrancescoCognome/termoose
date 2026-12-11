# TAB R5 — persistenza privata dei report (design e piano di verifica)

**Data:** 11 dicembre 2026  
**Stato:** design tecnico; implementazione non ancora validata.

## Obiettivo

Aggiungere persistenza locale opzionale ai report prodotti da TAB Read-Only Auditor, mantenendo stdout come comportamento predefinito. Il report deve poter essere consultato e cancellato esplicitamente; la retention deve essere configurabile senza cleanup automatico.

R5 non abilita Goose, task, polling, shell, rete applicativa, pubblicazione o modifiche al checkout.

## Decisioni di progetto

### 1. Directory e confine

- Directory fissa: `$HOME/.termoose/audits/`; nessun path di storage controllato dal chiamante.
- Creazione per componenti con directory descriptor e `O_NOFOLLOW`; rifiutare HOME o componenti che siano symlink, ownership non corrente o permessi non privati.
- Directory TAB e audits: owner UID corrente, mode `0700`; file report: owner UID corrente, mode `0600`, hard-link count 1.
- La directory deve essere disgiunta dal checkout sottoposto ad audit: rifiutare se storage e checkout si contengono reciprocamente.
- Nessun upload, sincronizzazione, connector, telemetria o copia fuori da HOME.

### 2. Persistenza atomica

- Default invariato: `--repo PATH` e `--triage-secrets PATH` emettono soltanto stdout.
- La persistenza richiede il flag esplicito `--persist-report`, ammesso solo con un audit.
- Accettare esclusivamente il report appena prodotto dal codice trusted, schema `TAB-repository-audit-v1`, report ID 32 caratteri esadecimali e JSON UTF-8 bounded (massimo 4 MiB).
- Serializzare JSON deterministico; creare un file temporaneo casuale nella stessa directory con `O_CREAT|O_EXCL|O_NOFOLLOW`, mode 0600; scrivere integralmente, fsync del file, pubblicazione atomica senza overwrite tramite hard link, unlink del temporaneo e fsync della directory.
- Se il report ID esiste già, fallire senza sovrascrivere. Se una fase fallisce, rimuovere soltanto il temporaneo creato dalla stessa operazione.
- Non registrare valori di segreti: il formato persistito è il report già redatto dal secret scanner. La persistenza non deve aggiungere payload, contenuti sorgente o variabili d'ambiente.

### 3. Consultazione e cleanup espliciti

Comandi CLI separati, read-only salvo cancellazione esplicita:
- `--list-reports`: elenco bounded dei soli report validi, con ID, data, checkout, HEAD e stato.
- `--show-report REPORT_ID`: carica e stampa il report identificato; ID validato, apertura no-follow, owner/mode/link-count/size verificati, schema e ID interni coerenti.
- `--delete-report REPORT_ID`: cancellazione esplicita di un solo report verificato; unlink relativo al directory descriptor e fsync directory.
- `--prune-reports --retention-days N`: cleanup esplicito dei report più vecchi di N giorni (range 1–3650), usando mtime del file. Nessuna retention automatica o esecuzione all'avvio.
- Directory o file inattesi, symlink, file speciali, ownership/perms non conformi, JSON corrotto, report oversized o conteggi oltre i limiti fanno fallire l'operazione senza seguirli o cancellarli.

Limiti iniziali: massimo 1.000 report, 4 MiB per report e 64 MiB aggregati; listing e cleanup verificano il limite aggregato prima di leggere o cancellare. La retention non cancella directory, configurazioni, workspace, cache o altri file.

## Interfaccia CLI prevista

```text
python -m coordination.worker.readonly_auditor --repo PATH [--persist-report]
python -m coordination.worker.readonly_auditor --triage-secrets PATH [--persist-report]
python -m coordination.worker.readonly_auditor --list-reports
python -m coordination.worker.readonly_auditor --show-report REPORT_ID
python -m coordination.worker.readonly_auditor --delete-report REPORT_ID
python -m coordination.worker.readonly_auditor --prune-reports [--retention-days N]
```

Le modalità sono mutuamente esclusive. Doctor e self-test restano read-only rispetto a checkout e storage utente; i test sintetici usano esclusivamente directory temporanee.

## Semantica degli errori

- Il fallimento della persistenza non deve trasformare un audit in `passed`: stampare il report redatto con un esito storage `blocked` e uscire con codice 2.
- Un errore di lettura/list/delete/prune non deve rivelare contenuti non validati né seguire symlink.
- Cancellazione e prune riportano solo ID/count, mai il contenuto del report.
- Un report con schema sconosciuto o ID incoerente non viene mostrato o cancellato automaticamente.

## Piano di test richiesto

1. Persistenza esplicita e default stdout-only.
2. Mode/owner/link count, no-follow e directory fisse.
3. Atomicità, fsync, collisione ID e nessun overwrite.
4. Rifiuto symlink su HOME, componenti, directory e report; rifiuto hardlink/file speciali.
5. Rifiuto storage dentro/fuori dal checkout con path overlap.
6. Rifiuto JSON corrotto, schema/ID non corrispondenti e report oversized.
7. List/show bounded e redatti; delete singolo; prune per mtime e retention range.
8. Nessun cleanup automatico, nessun accesso rete e invarianti execution/Goose.
9. Snapshot HEAD/index/source invariati e nessuna mutazione del checkout.
10. CI repository validator, router regressions e suite TAB; test Termux successivi solo con autorizzazione separata.

## Gate R5

R5 è implementata solo quando codice, test adversarial, documentazione e CI sulla head esatta sono verdi. Il passaggio su Termux (dry-run/doctor/self-test e prova storage sintetica, senza audit del repository se non autorizzato) richiede una nuova autorizzazione esplicita. R5 non apre R6 né i gate Goose.


## Stato implementazione — 11 dicembre 2026

La prima tranche repository R5 è implementata e in validazione:

- `coordination/worker/audit_report_store.py`: directory fissa sotto HOME, no-follow, ownership e mode privati, report JSON bounded e strict, atomic publish no-overwrite, list/show/delete e prune espliciti.
- `readonly_auditor.py`: `--persist-report` opt-in; stdout-only invariato per default; storage failure esce blocked. Doctor verifica mkdir/link/unlink/stat dir_fd e fsync; self-test esegue un round-trip del report store in HOME temporanea.
- Test dedicati per permessi, symlink, collisioni, schema/ID, JSON corrotto, limiti, retention, CLI e assenza di creazione storage implicita.
- Bundle pin-nato R3.5: source commit `21624cc8e4eb9c5b5f360943da97e8d394fc1c14`, worker tree `7c790bfa4c97ca9656bfc8a73a9b85d3ed9d9388`, 28 moduli / 392.110 byte.
- CI della head che include l'implementazione base e i test sintetici: push #2104 e pull_request #2105 SUCCESS. La successiva integrazione del manifest R3.5 richiede CI sulla head aggiornata.

R5 resta aperta fino a CI verde sulla head finale e review del diff. Nessun bundle R3.5 è stato installato o attivato su Termux; ogni prova dispositivo richiederà autorizzazione separata.
