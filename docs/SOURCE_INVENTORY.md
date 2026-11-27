# Inventario delle sorgenti e readiness alla migrazione

**Baseline:** 26 novembre 2026.  
**Scopo:** distinguere il codice disponibile nel repository dai componenti effettivamente verificati su Termux. Include le catture read-only del router (19:24) e dei launcher/configurazioni (22:07) del 26 novembre, ma non è una verifica live dell'esecuzione dei servizi.

## Sintesi

| Componente | Sorgente disponibile | Stato | Prossimo gate |
|---|---|---|---|
| Goose router | Ricostruzione compressa e cattura live del 26-11 in `docs/ROUTER_AUDIT_2026-11-26.md` | Sorgente live normalizzato con hash identico alla ricostruzione; tre duplicazioni ridondanti; nessuna verifica di esecuzione | Hardening e test offline prima della promozione in `apps/router/` |
| Agenda | archive/recovered-2026-11-22/agenda-v2.py; cattura launcher 26-11 | Snapshot storico; test operativi documentati; revisione statica con rischi aperti | Confronto hash/diff tra scripts/agenda.py e agenda.json catturati il 26-11 e snapshot 22-11; test su copie/snapshot sintetici |
| Script modelli | Launcher storici in `archive/recovered-2026-11-22/` e cattura read-only `termoose-launchers-audit-20261126-220758.tar.gz` analizzata in `docs/KNOWLEDGE_BASE_AUDIT_2026-11-26.md` | Argomenti Agenda/Coding derivati in `apps/router/termux_specs.py`; Chat e d1 restano multi-processo/non modellati | Test offline, lifecycle Chat + d1, poi revisione e deployment rehearsal autorizzata |
| TermSearch | Repository esterno `DioNanos/termsearch`; checkout locale separato | Sorgente esterna; audit locale ricevuto come archivio; modifiche locali da preservare | Backup e confronto del checkout prima di qualsiasi patch; integrazione tramite adapter |
| Goose | Progetto esterno | Dipendenza; installazione/configurazione Termux documentata storicamente | Fissare versione e interfaccia d'integrazione senza vendorizzare il progetto |
| Kai | Applicazione Android esterna | Non è parte del runtime Termoose implementato a questa baseline | Eventuale integrazione futura, separata e con contratto esplicito |

## Router Goose

- Snapshot di partenza: `archive/recovered-2026-11-22/router-v4.py`.
- Ricostruzione della revisione documentata come ultima testata: `archive/recovered-2026-11-22/router-last-tested.py.gz`.
- SHA256 del sorgente decompresso: `ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41`.
- La ricostruzione deriva dalla sequenza di patch documentata nella conversazione e supera controlli di sintassi Python e fixture statiche.
- La cattura read-only del 26 novembre ha acquisito il file live e il suo hash originale; dopo sanitizzazione normalizzata e rimozione delle tre duplicazioni ridondanti, il sorgente coincide esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale con la ricostruzione congelata.
- Compilazione Python e sintassi dei launcher shell superate sulla copia acquisita. Non sono stati avviati router, Goose o modelli e non è stata verificata l'esecuzione live.
- Il bundle non contiene metadati Git del checkout Termux; il commit locale resta sconosciuto.
- I test Termux del 22 novembre restano l'ultimo stato funzionale verificato noto; la cattura del 26 novembre verifica la provenienza del sorgente, non il comportamento runtime.

**Gate di migrazione:** correggere i difetti di sicurezza/lifecycle identificati; ampliare i test offline; definire mapping ai contratti v1 e piano di rollback; solo dopo promuovere una copia mantenuta in `apps/router/`.

## Agenda

- Snapshot disponibile: `archive/recovered-2026-11-22/agenda-v2.py`.
- SHA256 registrato per lo snapshot: `36676b33e89f45ff38fd6bec70e133b40451cbb8`.
- **Verifica provenienza 27-11:** il file archiviato è esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale identico al codice v2 fornito nella Parte 2 della chat (blocco iniziato a L5824). Il confronto è stato eseguito sulla copia del codice estratta dalla fonte chat e sul file versionato; esito `exact_match=true`.

- Le cronologie documentano lettura e scrittura Mindwtr tramite snapshot WebDAV/Nextcloud/rclone, oltre alla creazione e rilettura di eventi calendario.
- La revisione statica `docs/AGENDA_REVIEW.md` elenca rischi ancora da affrontare: concorrenza degli aggiornamenti snapshot, verifica restore, timezone, quoting shell, upload temporanei, validazione config e read-after-write calendario.
- La cattura launcher del 26 novembre include `scripts/agenda.py` e `agenda.json`, ma non è ancora stato eseguito un confronto hash/diff con lo snapshot 22-11. L'equivalenza non è assunta. La verifica esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale appena eseguita riguarda soltanto la copia archiviata 22-11 rispetto al codice della chat, non la cattura runtime del 26-11.
- L'utente ha confermato che non ci sono state modifiche successive ai test documentati del 22 novembre. Non è stato eseguito un test funzionale live dei servizi.

**Gate di migrazione:** acquisire il file runtime e configurazione senza modificarli; confrontare gli hash; creare fixture sintetiche Mindwtr/calendario; affrontare i rischi bloccanti; testare i percorsi rish/adb separatamente prima di spostare il codice in `apps/agenda/`.

## Privacy / Rizzo-PII

- Decisione utente: opzione A, microservizio Python separato, implementazione differita.
- Cattura Library del 23-11: Testo incollato.txt (535 righe) contiene un benchmark contestuale sintetico da 24 casi, il phone detector contestuale e un estratto di 145 righe del detector ONNX; il checkpoint atteso è sotto ~/kai-ecosystem/models/rizzo-pii-onnx, ma la presenza del file non è provata.
- Il benchmark non include il proprio output; lo scoring tratta BOUNDARY separatamente e non lo include nella precision, perciò la precision esatta sarebbe sovrastimata.
- Testo incollato(1).txt contiene un router storico del 23-11: cloud forwarding diretto e shadow logging dei primi 300 caratteri di testo utente.
- La cattura router del 26-11 conferma adapter PII non importato, dipendenza pseudonymizer mancante e suite PII non eseguita.
- Nessun microservizio o gate PII è presente nel codice mantenuto.

**Gate:** recuperare gli artefatti completi e il bundle 26-11; verificare checkpoint, pseudonymizer, dipendenze, output benchmark e flusso egress senza dati reali. Dettagli: PII_PIPELINE_AUDIT_2026-11-27.md.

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
