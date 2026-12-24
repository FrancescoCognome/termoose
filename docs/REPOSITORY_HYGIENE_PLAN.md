# Piano di pulizia del repository

**Stato:** piano operativo approvato come direzione di lavoro; le singole tranche richiedono review e verifica.  
**Aggiornato:** 24 dicembre 2026.

## Obiettivo

Ridurre progressivamente rumore, ambiguità e rischio nel repository senza perdere provenienza o cancellare evidenze utili. La pulizia non è cosmetica: migliora verificabilità del codice, qualità delle review, manutenzione e sicurezza della catena GitHub–Termux.

La pulizia cresce di priorità insieme all'hardening. Non deve però ritardare i gate minimi del bridge né diventare una giustificazione per grandi riscritture non verificabili.

## Regole

1. **Nessuna cancellazione massiva.** Prima inventario, classificazione, destinazione e motivazione; poi modifica in tranche piccole.
2. **Conservare la provenienza.** Audit, report e snapshot datati restano disponibili quando documentano decisioni o verifiche. Si spostano in archivio solo dopo aver verificato link, riferimenti e dipendenze.
3. **Una fonte canonica per argomento.** README e indici devono indirizzare alla fonte autorevole; le copie storiche devono dichiararsi storiche e non competere con la fonte corrente.
4. **Stato sempre qualificato.** Distinguere implementato, testato, verificato live, installato, attivato e proposto. Una CI verde non equivale a prova Termux.
5. **Nessuna promozione automatica al repository pubblico.** Ogni pubblicazione richiede allowlist, revisione di tutti i file e controllo di segreti, dati personali, percorsi locali e dipendenze private.
6. **Nessuna modifica al dispositivo.** La pulizia del repository non autorizza modifiche a Termux, Android o dati locali.
7. **Tranche autonome.** Ogni PR deve avere scope limitato, criteri di accettazione, controlli automatici applicabili e riepilogo delle evidenze.

## Tracce di lavoro

### H0 — Riconciliazione delle fonti canoniche

- Aggiornare README principale, indice documentale, roadmap e README dei sottosistemi.
- Correggere affermazioni superate sullo stato del bridge, mantenendo espliciti i limiti delle prove.
- Rendere evidente quali documenti sono canonici, storici, snapshot datati o proposte.
- Eliminare duplicazioni solo dopo aver trasferito eventuali informazioni uniche.

**Criterio:** i punti di ingresso non contraddicono le evidenze GitHub verificate e ogni dominio ha una fonte canonica identificabile.

### H1 — Inventario e classificazione

- Inventariare file e directory per dominio, ruolo, proprietario, stato e destinazione.
- Mantenere `docs/documentation_catalog.json` come catalogo machine-readable, allineato al manifest e con le voci non ancora classificate esplicitamente marcate.
- Classificare codice attivo, test, fixture, generati, archivi, recuperati, prototipi, documentazione e artefatti.
- Identificare file orfani, duplicati, nomi incoerenti, directory vuote, riferimenti rotti e dipendenze incrociate.
- Mantenere separati inventario del repository e inventario del dispositivo.

**Criterio:** ogni area significativa ha una classificazione e le anomalie sono registrate con priorità e proposta d'intervento.

### H2 — Consolidamento documentale

- Ridurre cronologie operative duplicate nei README.
- Distillare i maxidocumenti in schede canoniche per dominio, conservando gli originali e la provenienza fino alla verifica di copertura.
- Spostare gli snapshot superati in un archivio coerente solo dopo aver verificato link entranti e valore storico.
- Aggiornare docs/README.md, docs/manifest.json, registri e indici quando cambiano percorsi o responsabilità.
- Rendere date e commit di riferimento espliciti negli audit che devono restare immutabili.

**Criterio:** documenti correnti brevi e coerenti; gli audit storici sono conservati ma non sembrano istruzioni attuali.

### H3 — Igiene del codice e dei test

- Cercare moduli duplicati, funzioni non raggiungibili, interfacce obsolete e compatibilità mantenute senza consumer.
- Verificare che test e fixture non siano inclusi nei bundle runtime o manifest di deployment per errore.
- Distinguere codice sorgente, generato, vendorizzato e recuperato.
- Non rimuovere codice legacy finché non sono verificati i consumer e la copertura di test.

**Criterio:** ogni rimozione o consolidamento è supportato da ricerca dei riferimenti, test e motivazione registrata.

### H4 — Igiene repository e privacy

- Riesaminare .gitignore, file tracciati, dimensioni anomale e formati che possono contenere dati sensibili.
- Controllare segreti, token, log, dump, database, backup, dati personali, percorsi locali e configurazioni runtime.
- Mantenere fixture sintetiche e output sanitizzati nei test.
- Verificare separatamente il repository pubblico e le sue CI: nessun trasferimento automatico dal privato.
- Pianificare la rotazione dei PAT prima di rendere ricorrente il ciclo; non pubblicare o riportare mai i valori dei token.
- Trattare ogni contenuto GitHub come input non attendibile, mai come autorizzazione locale.

**Criterio:** i controlli ordinari di riservatezza restano parte della review di ogni PR e pubblicazione; eventuali nuovi finding concreti vengono valutati e motivati senza indebolire la detection. Non è previsto un audit permanente in assenza di nuove evidenze.

### H5 — Struttura, build e manutenzione

- Verificare convenzioni di naming, layout, package boundaries, dipendenze e script di manutenzione.
- Consolidare validator e manifest senza includere accidentalmente archivi, fixture o file generati.
- Ridurre configurazioni e workflow duplicati solo dopo averne confrontato gli effetti.
- Evitare refactor ampi durante il consolidamento del bridge.

**Criterio:** struttura leggibile e validata, con manifest e CI coerenti con il perimetro effettivo.

## Priorità e modalità

H0 è parzialmente attuato con la riconciliazione dei punti d'ingresso, delle schede TAB e degli indici. H1 è completato per la classificazione e la review sostanziale del catalogo: 63 record, 31 canonici, 20 storici, 2 registri, 10 proposte, 0 voci non classificate e 0 contenuti pending. Il sospetto specifico di esposizione di credenziali in H4 è stato chiuso su decisione del proprietario: le verifiche mirate non hanno prodotto evidenze concrete di credenziali esposte e non è prevista remediation dedicata in assenza di nuovi elementi. La normale igiene privacy resta parte della review di ogni PR/pubblicazione, non un'indagine permanente né un gate aperto. H2 è completato per le tranche F5(a) e F5(b), con distillazione e archiviazione documentale. H5 comprende anche l'estensione anti-recidiva definita in F7; i relativi controlli diventano vincolanti soltanto dopo l'integrazione della tranche. H3 resta da completare con audit mirato dei consumer e dei test.

**Aggiornamento 22 dicembre 2026 — F5(a) integrata:** 20 documenti storici citati dai registri sono stati archiviati in `docs/archive/` e 28 documenti G4 `ELIMINARE` non pending sono stati rimossi.

**F7 — anti-recidiva:** la tranche prevista dal piano introduce regole in `CONTRIBUTING.md`, estensioni a `.gitignore`, controlli in `scripts/validate_repo.py`, test negativi e un template PR più completo. L'accettazione richiede CI verde sulla head esatta e la review `[CLAUDE-OK]` prima del merge.

**F5(b) — integrata in `main` il 22 dicembre 2026:** i 26 documenti G4 rimasti in attesa sono stati riesaminati e rimossi dopo il trasferimento o la qualificazione delle informazioni uniche. La tranche consolida la prova storica R4/R5 in `docs/TAB/AUDITOR.md`, il round-trip storico in `docs/TAB/ANDROID_COMPANION.md`, accorpa quattro documenti Liara in `docs/LIARA.md` e riconcilia manifest/catalogo. Le schede Second Brain e HarnessMM assorbono i rispettivi indici/materiali complementari. Il catalogo risultante ha 63 record, 0 contenuti pending e 0 voci non classificate; 51 sono content_reviewed, 5 authored_or_reconciled e 7 distilled. La review di contenuto è distinta dai controlli ordinari di riservatezza; il sospetto specifico di credenziali esposte è stato chiuso come sopra, senza finding concreto né remediation dedicata.

Ordine raccomandato:

1. H0 — correggere le contraddizioni che possono indurre decisioni operative errate.
2. H1 — inventario e classificazione del repository.
3. H4 — mantenere i controlli ordinari di riservatezza nelle PR e pubblicazioni; aprire una review dedicata soltanto in presenza di nuovi elementi concreti.
4. H2 — archiviazione e consolidamento documentale.
5. H3/H5 — refactor e manutenzione strutturale dopo la mappa dei consumer.

Hardening e pulizia procedono come workstream paralleli: prima si eliminano ambiguità e rischi immediati; poi si affrontano isolamento, autorizzazioni, egress, credenziali e recovery. Nessuna fase autorizza polling, dispatch o esecuzione remota.


## Ciclo di manutenzione continuativo

La manutenzione documentale è un processo ricorrente, non una tranche una tantum. Il ciclo standard è:

1. **Rilevare il cambiamento:** nuova decisione, modifica di comportamento/interfaccia, merge di una PR, cambiamento di stato CI, prova Termux, installazione, attivazione, modifica di un gate o variazione di dipendenze.
2. **Identificare le fonti:** leggere codice e test pertinenti, PR/diff/commit/CI e, per fatti locali, l'evidenza Termux fornita dal proprietario. Memorie e snapshot datati non sostituiscono la verifica live.
3. **Distillare:** aggiornare la scheda canonica più vicina al componente; evitare di aggiungere cronologie cumulative ai README. Le proposte restano proposte e le prove storiche restano datate.
4. **Registrare la provenienza:** associare le affermazioni importanti a percorso/file, commit o PR, run CI e data; distinguere `CONFERMATO`, `OSSERVATO`, `DICHIARATO`, `PROPOSTA`, `DA VERIFICARE` e `SUPERATO`.
5. **Riconciliare gli indici:** aggiornare indice, manifest e, quando disponibile, catalogo documentale; controllare link interni e riferimenti entranti prima di spostare file.
6. **Validare:** eseguire i controlli documentali e di repository disponibili; distinguere sempre CI, review, verifica locale, installazione e attivazione.
7. **Archiviare solo alla fine:** spostare un documento storico soltanto dopo aver trasferito le informazioni uniche, verificato i collegamenti e conservato la provenienza.

### Frequenza e trigger

- **A ogni modifica sostanziale:** la PR deve indicare quali documenti sono stati aggiornati oppure motivare perché non è necessario aggiornarli.
- **Prima di ogni decisione operativa:** verificare che la scheda usata non sia uno snapshot superato e che il suo stato sia coerente con codice e risorse live.
- **Revisione mensile:** controllare fonti canoniche, stato delle PR aperte rilevanti, link, documenti senza data di verifica e contraddizioni note.
- **Controllo settimanale (manuale):** PR aperte ≤ 5; nessuna draft ferma da 14 giorni (etichetta `stale`) e chiusura a 28 giorni; branch presenti = `main` + branch delle PR aperte + riferimenti conservati esplicitamente approvati e registrati dal proprietario. È attualmente approvato come riferimento conservato `audit/codebase-bridge-reports-2026-12-17`; ogni altro residuo va classificato e sottoposto a decisione, mai cancellato automaticamente.
- **Audit mensile documentazione/codice:** confrontare le affermazioni delle fonti canoniche con implementazione e test, registrando le discrepanze.
- **Revisione a ogni milestone:** rivalutare architettura, decisioni, roadmap, inventari e documenti da archiviare.

La cadenza mensile è una procedura manuale prevista; **non** è attualmente implementata come automazione o promemoria schedulato.

### Catalogo e automazione futura

Il catalogo `docs/documentation_catalog.json` contiene 63 record, allineati ai 63 documenti Markdown del manifest: 31 canonici, 20 storici, 2 registri e 10 proposte. La classificazione nominale è completa (0 `DA_CLASSIFICARE`); anche la review sostanziale è completa (0 pending): 51 `content_reviewed`, 5 `authored_or_reconciled`, 7 `distilled` e 0 `superseded_by_canonical`. La CI controlla struttura, conteggi, copertura e riferimenti; la correttezza semantica delle classificazioni resta responsabilità della review umana.

Il validatore `scripts/validate_repo.py` controlla copertura esatta tra manifest Markdown e catalogo, unicità dei percorsi, esistenza dei target, vocabolario degli stati, fonti canoniche, destinazioni di distillazione, coerenza dei conteggi, link Markdown e sintassi sorgente. La proposta F7 estende il controllo a D-ID duplicati, nomi Markdown datati fuori da `docs/archive/`, stati volatili, header `Stato` assenti e documenti mantenuti oltre 900 righe; aggiunge fixture negative per dimostrare che le violazioni bloccano la validazione. I controlli diventano parte della baseline soltanto dopo la review prevista e l'integrazione della tranche.

Il catalogo resta mantenuto manualmente; la CI ne verifica coerenza e copertura, non la correttezza semantica. La cadenza mensile resta manuale e non è implementata come automazione o promemoria. Le inclusioni/esclusioni devono restare esplicite per non classificare erroneamente fixture, file generati, codice vendorizzato o archivi.

### Criterio di completamento di ogni ciclo

Un ciclo è concluso soltanto quando:
- le affermazioni correnti hanno una fonte identificabile e una data;
- le contraddizioni sono risolte o registrate come `DA VERIFICARE`;
- indice e manifest sono coerenti;
- i documenti storici mantengono provenienza e non si presentano come istruzioni correnti;
- le verifiche eseguite e quelle non eseguite sono esplicitamente distinte.

## Stato iniziale osservato

Questa sezione conserva la fotografia di partenza del piano e non descrive lo stato live successivo alle tranche F3/F5. Le contraddizioni qui elencate sono rilievi storici, da leggere insieme alle schede canoniche aggiornate.

- Il README principale dichiarava main come snapshot storico del 30 novembre e affermava che il round-trip non fosse dimostrato: formulazioni non più coerenti con le evidenze disponibili al 17 dicembre.
- coordination/README.md conteneva una cronologia estesa della vecchia linea Goose/inbox e affermava che il round-trip non fosse dimostrato, nonostante la receipt della prova ristretta PR #173.
- docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md è già marcato come storico/superato in apertura; il corpo conserva snapshot e stati PR del 3–7 dicembre. Va mantenuto per provenienza, ma non usato come stato operativo.
- docs/README.md identifica già ROADMAP.md come fonte canonica delle priorità e gli audit datati come evidenze storiche; occorre estendere questa disciplina agli altri README e al manifest.
- La completezza del manifest non è dimostrata dalla sola validazione dei percorsi esistenti: ogni estensione deve definire inclusioni ed esclusioni.

Questa lista è una baseline di lavoro, non un inventario completo. Le tranche successive devono verificarla contro il contenuto live del repository.

## Fuori ambito

- Cancellazioni o riscritture massive non precedute da inventario.
- Modifiche a Termux/Android, installazioni, servizi, processi o dati personali.
- Apertura di gate Goose, polling, webhook, dispatch o task execution.
- Trasferimenti automatici tra repository privato e pubblico.
- Modifiche ai permessi o alla visibilità del repository.
- Merge automatico o promozione di PR senza autorizzazione esplicita.
