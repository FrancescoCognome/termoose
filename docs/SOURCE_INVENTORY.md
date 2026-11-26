# Inventario delle sorgenti e readiness alla migrazione

**Baseline:** 26 novembre 2026.  
**Scopo:** distinguere il codice disponibile nel repository dai componenti effettivamente verificati su Termux. Questo inventario non è un audit live del dispositivo.

## Sintesi

| Componente | Sorgente disponibile | Stato | Prossimo gate |
|---|---|---|---|
| Goose router | Ricostruzione compressa in `archive/recovered-2026-11-22/` | Snapshot ricostruito; controlli statici superati; non eseguito su Termux in questa fase | Confronto autorizzato con il file runtime e test di regressione prima della migrazione |
| Agenda | `archive/recovered-2026-11-22/agenda-v2.py` | Snapshot storico; test operativi documentati; revisione statica con rischi aperti | Confronto con il file runtime, test su copie/snapshot sintetici e revisione dei rischi |
| Script modelli | Launcher storici in `archive/recovered-2026-11-22/` | Materiale di riferimento, non installatori supportati | Inventario runtime e verifica individuale dei percorsi/dipendenze |
| TermSearch | Repository esterno `DioNanos/termsearch`; checkout locale separato | Sorgente esterna; audit locale ricevuto come archivio; modifiche locali da preservare | Backup e confronto del checkout prima di qualsiasi patch; integrazione tramite adapter |
| Goose | Progetto esterno | Dipendenza; installazione/configurazione Termux documentata storicamente | Fissare versione e interfaccia d'integrazione senza vendorizzare il progetto |
| Kai | Applicazione Android esterna | Non è parte del runtime Termoose implementato a questa baseline | Eventuale integrazione futura, separata e con contratto esplicito |

## Router Goose

- Snapshot di partenza: `archive/recovered-2026-11-22/router-v4.py`.
- Ricostruzione della revisione documentata come ultima testata: `archive/recovered-2026-11-22/router-last-tested.py.gz`.
- SHA256 del sorgente decompresso: `ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41`.
- La ricostruzione deriva dalla sequenza di patch documentata nella conversazione e supera controlli di sintassi Python e fixture statiche.
- Non è stata confrontata con il file runtime sul telefono né eseguita in questa tranche.
- I risultati dei test Termux del 22 novembre restano l'ultimo stato verificato noto, in base alla cronologia confermata dall'utente; non costituiscono una nuova verifica del file ricostruito.

**Gate di migrazione:** acquisire il sorgente runtime senza modificarlo; calcolare hash; confrontare con la ricostruzione; documentare ogni differenza; testare la versione candidata in ambiente isolato; solo dopo promuoverla in `apps/router/`.

## Agenda

- Snapshot disponibile: `archive/recovered-2026-11-22/agenda-v2.py`.
- SHA256 registrato per lo snapshot: `36676b33e89f45ff38fd6bec70e133b40451cbb8`.
- Le cronologie documentano lettura e scrittura Mindwtr tramite snapshot WebDAV/Nextcloud/rclone, oltre alla creazione e rilettura di eventi calendario.
- La revisione statica `docs/AGENDA_REVIEW.md` elenca rischi ancora da affrontare: concorrenza degli aggiornamenti snapshot, verifica restore, timezone, quoting shell, upload temporanei, validazione config e read-after-write calendario.
- L'utente ha confermato che non ci sono state modifiche successive ai test documentati del 22 novembre. Non è stato eseguito un nuovo audit del telefono.

**Gate di migrazione:** acquisire il file runtime e configurazione senza modificarli; confrontare gli hash; creare fixture sintetiche Mindwtr/calendario; affrontare i rischi bloccanti; testare i percorsi rish/adb separatamente prima di spostare il codice in `apps/agenda/`.

## TermSearch e dipendenze esterne

TermSearch mantiene il proprio repository e ciclo di sviluppo. L'archivio di audit locale ha mostrato modifiche non pubblicate rispetto al commit upstream di riferimento; queste devono essere preservate. Brave è presente nel codice locale ma non dispone ancora di API key configurata; Tavily non è ancora integrato. Le chiavi non sono prerequisiti per test simulati. Il resolver locale sulla porta 5354 è stato confermato dall'utente come operativo e condiviso con il traffico del telefono.

Questi dettagli appartengono al lavoro di integrazione TermSearch e non autorizzano a copiare il checkout nel monorepo.

## Regole di promozione

Una sorgente può passare da archivio a codice mantenuto solo quando sono disponibili:

1. provenienza e hash della sorgente;
2. confronto con l'ultima versione effettivamente usata;
3. dipendenze e configurazione documentate;
4. contratto input/output e gestione errori;
5. test automatici ripetibili con dati sintetici;
6. revisione di sicurezza e privacy;
7. piano di compatibilità, attivazione e rollback;
8. documentazione aggiornata e CI verde.

## Esclusioni esplicite

- Nessun codice storico è considerato pronto per il deployment solo perché supera un controllo sintattico.
- Nessun file runtime viene sostituito durante la migrazione documentale.
- Nessuna API key, database personale, snapshot Mindwtr, calendario esportato, modello GGUF o log operativo va aggiunto al repository.
- Nessuna dipendenza esterna viene vendorizzata per comodità.
