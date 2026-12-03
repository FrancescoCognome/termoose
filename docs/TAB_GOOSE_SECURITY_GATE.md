# TAB — Goose execution security gate

**Stato: APERTO.** L'executor Goose V1-AD è presente come codice di ricerca nella PR #93, ma resta hard-disabled. Nessuna invocazione automatica da TAB è autorizzata.

## Ambito

Questo gate riguarda esclusivamente l'invocazione automatica di Goose da parte di TAB su task remoti o contenuti repository. L'uso manuale di Goose avviato direttamente dall'utente è distinto e non costituisce autorizzazione per TAB.

## Rischio tecnico noto

Nel profilo Termux principale Goose opera con i permessi del processo e dello stesso Android UID. Non è stato dimostrato un confine OS che limiti filesystem, processi e rete alla workspace TAB. Di conseguenza Goose potrebbe raggiungere file, configurazioni, credenziali, processi e servizi accessibili allo stesso UID.

Prompt, cwd, branch Git, LocalPolicy, approval modes Goose, directory dedicata e PRoot non sono una sandbox. Timeout, limiti output e terminazione process-group best-effort sono controlli applicativi, non confinamento kernel.

**Non risulta acquisita un'accettazione informata e separata di questo rischio per l'esecuzione automatica TAB.** La precedente nota V1-AD che descriveva il rischio come già accettato è superseduta: la presenza di una proposta nel branch o di un grant configurabile non prova il consenso del supervisore.

## Condizioni per chiudere il gate

Prima di qualsiasi invocazione TAB → Goose devono essere documentate e verificate tutte le condizioni applicabili:

1. **Identità e configurazione:** versione/percorso CLI e lista delle estensioni abilitate, tramite ispezione read-only e minimizzata. Non acquisire né condividere valori di configurazione o segreti.
2. **Confine o rischio residuo:** dimostrare con test avversariali un confine OS effettivo su filesystem, processi e rete; oppure ottenere una decisione esplicita, informata e separata del supervisore che accetti il rischio same-UID dopo aver esaminato gli asset esposti. La seconda opzione non può essere descritta come sandbox.
3. **Segreti:** TAB non deve leggere, copiare, stampare o iniettare token general-purpose. L'executor non legge più `KAI_ROUTER_KEY` né `auth.env`. La configurazione Goose personale resta potenzialmente accessibile allo stesso UID: questo rischio deve essere trattato prima dell'uso.
4. **Processi e risorse:** verificare timeout, limiti output/turni, terminazione dei discendenti, comportamento su crash e stato incerto. Le misure best-effort devono essere dichiarate come tali.
5. **Task non attendibili:** testare prompt injection, scope escape, path traversal, symlink, tentativi di accesso a HOME/configurazioni e richieste di rete. La policy locale non deve essere modificabile dal task.
6. **Prova sintetica:** prima un dry-run senza task code, poi un test sintetico autorizzato in ambiente concordato; nessun task reale durante il gate.
7. **Autorizzazione separata:** dopo la chiusura documentata del gate, richiedere un'autorizzazione one-shot del supervisore distinta dalla LocalPolicy. L'autorizzazione alla pubblicazione resta separata.
8. **Deployment:** qualunque modifica a Termux/Android, configurazione Goose, servizi o policy locali richiede un'autorizzazione di deployment separata, backup e rollback.

## Enforcement nel codice

- `GOOSE_EXECUTION_GATE_PASSED = False` è un kill switch statico nel modulo executor.
- CLI, API Python e preflight rifiutano l'invocazione prima di leggere la policy, accedere al repository, fare claim o avviare subprocess.
- LocalPolicy con `allow_goose_execution: true` non può aprire il gate.
- Anche dopo un futuro gate pass, il percorso richiederà flag espliciti one-shot per autorizzazione del supervisore e presa d'atto del rischio same-UID, oltre al grant locale.
- Il task remoto non può fornire né ampliare questi grant.
- La pubblicazione richiede un grant e un comando separati; resta limitata a branch e draft PR.

Il valore statico del gate può cambiare soltanto in una modifica successiva, dopo le evidenze richieste e una review dedicata. Non deve essere commutabile tramite environment variable, file task o policy remota.

## Stato verificato al 3 dicembre 2026

- [x] Il rischio same-UID e l'assenza di sandbox sono documentati.
- [x] Il codice TAB è stato modificato per rifiutare l'esecuzione prima di ogni accesso remoto quando il gate è chiuso.
- [x] L'executor non legge né inietta più il token router condiviso.
- [x] Versione e percorso CLI verificati read-only; inventario nomi/flag estensioni già acquisito il 28 novembre 2026 (autovisualiser e developer entrambe abilitate). Versione 1.6.0 e help riconfermati il 3 dicembre; l'inventario estensioni resta datato e non prova modifiche successive.
- [ ] Confine OS dimostrato oppure accettazione informata del rischio same-UID.
- [ ] Test avversariali e prova sintetica indipendente completati.
- [ ] Gate formalmente chiuso con evidenze.
- [ ] Autorizzazione one-shot separata del supervisore.
- [ ] Autorizzazione separata per eventuale deployment Termux.

**Conclusione:** TAB resta Git-only. Nessun task remoto viene eseguito da Goose, nessun segreto viene letto e nessuna modifica runtime è autorizzata o effettuata.
