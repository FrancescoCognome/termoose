# Piano di pulizia del repository

**Stato:** piano operativo approvato come direzione di lavoro; le singole tranche richiedono review e verifica.  
**Aggiornato:** 18 dicembre 2026.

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

H0 è parzialmente attuato con la riconciliazione dei punti d'ingresso, delle schede TAB e degli indici. H1 è avviato con un catalogo di 63 record: 31 canonici, 20 storici, 2 registri, 10 proposte e 0 voci prive di classificazione. La struttura e la copertura sono controllate dalla CI; la review sostanziale del catalogo corrente è stata completata (0 record pending). Il sospetto specifico di esposizione di credenziali in H4 è stato chiuso su decisione del proprietario: le verifiche mirate non hanno prodotto evidenze concrete di credenziali esposte e non è prevista remediation dedicata in assenza di nuovi elementi. La normale igiene privacy resta parte della review di ogni PR/pubblicazione, non un'indagine permanente né un gate aperto. H2 è avviato con la distillazione di TermSearch e Liara in una scheda per dipendenza. H5 ha una prima validazione automatica del catalogo, ancora da estendere. H3 resta da eseguire con audit mirato dei consumer e dei test.

**Aggiornamento 22 dicembre 2026 — F5(a) integrata:** 20 documenti storici citati dai registri sono stati archiviati in `docs/archive/` e 28 documenti G4 `ELIMINARE` non pending sono stati rimossi.

**F5(b) — tranche proposta, non ancora integrata:** la review dei 26 documenti G4 rimasti in attesa ha confermato che sono eliminabili dopo il trasferimento o la qualificazione delle informazioni uniche. La tranche consolida la prova storica R4/R5 in `docs/TAB/AUDITOR.md`, il round-trip storico in `docs/TAB/ANDROID_COMPANION.md`, rimuove i riferimenti obsoleti alla matrice di migrazione, accorpa quattro documenti Liara in `docs/LIARA.md` e riconcilia manifest/catalogo. Le schede Second Brain e HarnessMM dichiarano già l'assorbimento dei rispettivi indici/materiali complementari. Il catalogo risultante ha 63 record, 0 contenuti pending e 0 voci non classificate; 51 sono content_reviewed, 5 authored_or_reconciled e 7 distilled. La review di contenuto è distinta dai controlli ordinari di riservatezza; il sospetto specifico di credenziali esposte è stato chiuso come sopra, senza finding concreto né remediation dedicata.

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
- **Revisione a ogni milestone:** rivalutare architettura, decisioni, roadmap, inventari e documenti da archiviare.

La cadenza mensile è una procedura manuale prevista; **non** è attualmente implementata come automazione o promemoria schedulato.

### Catalogo e automazione futura

Il catalogo `docs/documentation_catalog.json` contiene 92 record escluso il catalogo stesso e traccia percorso, dominio, ruolo, stato, distillazione, fonte canonica e data di revisione. Tutte le voci hanno una classificazione nominale; 32 record che inizialmente risultavano DA_CLASSIFICARE sono stati assegnati a una categoria. La classificazione nominale non equivale alla review sostanziale: 77 record attendono ancora una review dei contenuti; 2 sono effettivamente marcati come revisionati il 17 dicembre, 5 sono stati scritti o riconciliati, 8 distillati in schede canoniche e 0 sostituiti da documenti canonici. Queste categorie sono distinte e non vengono sommate al conteggio delle review completate. `nominal_classification_complete` è true perché non restano voci DA_CLASSIFICARE; `content_review_complete` è false perché 77 voci attendono una review sostanziale. Durante H1 si completeranno la review sostanziale, le dipendenze, la provenienza e i documenti sostituiti. La versione corrente del validatore è in `scripts/validate_repo.py`: controlla copertura esatta tra manifest Markdown e catalogo, unicità dei percorsi, esistenza dei target, vocabolario degli stati, fonti canoniche, destinazioni di distillazione e coerenza dei conteggi. Rifiuta status privi di contatore e voci di vocabolario non implementate (tra cui `SPECIFICA` e `DA_VERIFICARE`, finché non avranno semantica di copertura). I test unitari sono in `tests/docs/test_documentation_catalog.py` e il controllo è eseguito dalla CI. Restano da estendere il controllo semantico delle classificazioni, le dipendenze tra documenti e i riferimenti ai documenti archiviati. Le inclusioni/esclusioni dovranno essere esplicite per non classificare erroneamente fixture, file generati, codice vendorizzato o archivi.

Il catalogo resta un file statico mantenuto manualmente, ma la sua struttura e la copertura rispetto al manifest sono ora controllate dalla CI. La correttezza semantica delle classificazioni richiede ancora review umana. La cadenza mensile resta manuale e non è implementata come automazione o promemoria.

### Criterio di completamento di ogni ciclo

Un ciclo è concluso soltanto quando:
- le affermazioni correnti hanno una fonte identificabile e una data;
- le contraddizioni sono risolte o registrate come `DA VERIFICARE`;
- indice e manifest sono coerenti;
- i documenti storici mantengono provenienza e non si presentano come istruzioni correnti;
- le verifiche eseguite e quelle non eseguite sono esplicitamente distinte.

## Stato iniziale osservato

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
