# Inventario M1 — repository e riferimenti per Segretar IA

**Stato:** INVENTARIO GITHUB COMPLETATO CON LIMITI DICHIARATI  
**Data della rilevazione:** 19 dicembre 2026  
**Ambito:** repository principale, repository pubblico selettivo, struttura Git, branch, PR, riferimenti indicizzati e dipendenze documentali.  
**Metodo:** lettura delle API GitHub, alberi Git ricorsivi, metadati PR/branch e code search. Nessuna modifica a `main`, nessun merge, nessuna cancellazione di branch o PR, nessuna operazione su Termux/Android.

## 1. Esito sintetico

La scelta meno onerosa resta **conservare il repository principale e riorganizzarlo al suo interno**. Non emerge una ragione sufficiente per creare un terzo repository.

Il problema dominante non è il nome `termoose`: è la combinazione di una baseline `main` arretrata, una grande quantità di branch e PR ancora aperti, documentazione cresciuta più rapidamente della sua revisione sostanziale e confini non sempre evidenti tra componenti correnti e legacy.

Una nuova repository non eliminerebbe automaticamente questi problemi. Richiederebbe invece una selezione e un trasferimento controllato di codice, cronologia, contratti, documentazione e verifiche, mantenendo nel frattempo il repository attuale come fonte storica. La riorganizzazione in-place conserva provenienza e collegamenti e permette di selezionare una baseline nuova senza trascinare tutte le PR storiche.

**Raccomandazione:** non creare un terzo repository; non rinominare ancora lo slug GitHub; costruire prima una baseline selettiva e verificabile nello stesso repository. La rinomina dello slug potrà essere valutata come ultimo passaggio infrastrutturale, dopo la stabilizzazione della baseline e la mappa dei riferimenti.

## 2. Baseline osservate

### Repository principale

- Repository: `FrancescoCognome/termoose`.
- Visibilità: `public`, intenzionalmente temporanea per scelta del proprietario. Non è un'anomalia e questo inventario non propone di modificarla.
- Branch predefinito: `main`.
- HEAD di `main`: `5253d54e89f94676f5a09c75c7450254cd121b00`, commit del 17 dicembre 2026.
- Albero Git di `main`: **353 voci**.
- Documenti Markdown sotto `docs/`: **103**.
- `docs/manifest.json`: 103 percorsi, baseline dichiarata 15 dicembre 2026.
- `docs/documentation_catalog.json`: assente da `main`.
- Workflow GitHub Actions presente su `main`: un workflow di validazione repository.

La documentazione di `main` non riflette ancora integralmente il lavoro già presente nelle PR successive. Per esempio, il README conserva la formulazione secondo cui `main` sarebbe uno snapshot storico del 30 novembre, mentre la HEAD effettiva è il merge del 17 dicembre della PR #172. Questa discrepanza è già affrontata nella linea documentale #175 e successive, ma non è ancora arrivata a `main`.

### Linea documentale di sviluppo

La PR #175 parte da `main` e introduce una prima riconciliazione:

- HEAD osservata: `9809eb517dccdf5e7b03a8e9b22b9760d0533755`.
- 159 commit rispetto a `main`.
- 32 file modificati nel confronto con `main`.
- Albero: **375 voci**, con **120 documenti Markdown** sotto `docs/`.
- Introduce `docs/documentation_catalog.json`, con 120 record.

La catena successiva è:

| PR | Base | Branch head | Commit dichiarati nella PR | Stato |
|---|---|---|---:|---|
| #175 | `main` | `docs/repository-hygiene-reconciliation-20261217` | 159 | aperta, draft |
| #187 | #175 | `docs/threat-model-error-containment-rebased-20261218` | 11 | aperta, draft |
| #188 | #187 | `docs/tab-execution-bridge-spec-rebased-20261218-v2` | 8 | aperta, draft |
| #189 | #188 | `docs/second-brain-rag-consolidated-20261218` | 10 | aperta, draft |
| #190 | #189 | `docs/mercury-agent-dependency-rebased-20261218` | 22 | aperta, draft |
| #191 | #190 | `docs/harnessmm-agent-intelligence-20261219` | 30 | aperta, draft |
| #192 | #191 | `docs/segretar-ia-migration-plan-20261219` | 33 | aperta, draft |

I conteggi della tabella sono quelli restituiti da GitHub per ciascuna PR rispetto alla propria base, non vanno sommati come se fossero commit indipendenti. La catena è mergeable secondo i metadati GitHub, ma resta draft e non è stata integrata.

La head #192 osservata prima dell'aggiunta del filtro CI per la PR inventario era `9c9280c5000272423d8155c45b330052f8233f5e`. Su quella head la CI Repository validation #50538976137 risultava **SUCCESS**. È stata poi aggiunta alla configurazione CI la base della presente PR; la nuova head e la relativa CI devono essere verificate separatamente.

### Branch e PR aperte

Rilevazione paginata GitHub:

- **180 branch** nel repository principale, incluso `main`.
- **108 PR aperte** nella fotografia di base, precedente all'apertura delle PR #193 e #194. Dopo la creazione delle due PR e dei relativi branch, la rilevazione corrente è **182 branch e 110 PR aperte**: 108 draft e 2 non-draft.
- **106 PR draft** e **2 non-draft**: #178 (audit privacy) e #179 (cleanup smoke receipt).
- La PR #181 è una linea separata basata direttamente su `main`, ancora draft, con 59 commit dichiarati. Consolida il lavoro sorgente #174 e #179; le PR sorgente non vanno integrate separatamente mentre #181 resta la candidata di consolidamento.
- Sono presenti numerose linee storiche TAB, Goose, Android bridge, router, documentazione e audit, oltre alla catena più recente #175 → #192.

La quantità di branch e PR è un dato strutturale importante, ma **non costituisce un'autorizzazione a chiuderli o cancellarli**. Alcuni branch conservano esperimenti, prove, decisioni e correzioni che possono essere necessarie per ricostruire la provenienza. Prima di ogni potatura serve una mappa PR→branch→base→contenuto unico→eventuale successore.

### Repository pubblico selettivo

- Repository: `FrancescoCognome/termoose-public`.
- Visibilità: pubblica.
- Albero `main`: **28 voci**.
- Branch: **3**.
- PR aperte: **1**, #1, draft, nella fotografia di base precedente alla PR #5. Dopo l'apertura della PR #5, il repository pubblico ha **4 branch e 2 PR aperte**, entrambe draft.
- Contenuto osservato: schemi JSON versionati, esempi sintetici validi/invalidi, validatore e workflow CI.
- Il README lo definisce esplicitamente una pubblicazione curata e indipendente, non un mirror. Esclude cronologia privata, inventari dispositivo, audit derivati da conversazioni, configurazioni runtime, bundle di deployment e log personali.
- Il README dichiara che non è concessa una licenza di riuso/modifica/redistribuzione; anche i metadati GitHub non mostrano una licenza.

Il repository pubblico ha quindi una funzione diversa dal principale. Va mantenuto indipendente e selettivo; non va trasformato in copia integrale durante la migrazione. La pubblicazione temporanea del repository principale non modifica questa separazione.

## 3. Mappa delle occorrenze e classificazione

La code search GitHub sul repository principale ha restituito, alla rilevazione:

- **146 file** contenenti `Termoose` (ricerca case-insensitive).
- Distribuzione per estensione dei file trovati: 79 Markdown, 42 Python, 22 JSON e 3 YAML.
- **28 file** contenenti `KAI_ROUTER_KEY`.
- **33 file** contenenti `kai_router`.
- **42 file** contenenti `TermSearch`.
- Nessun risultato per `Segretar` su `main`, coerentemente con il fatto che il nuovo nome è introdotto nella linea di PR, non nella baseline principale.

I 146 risultati sono file che contengono il termine, non il numero totale delle occorrenze testuali. I risultati sono stati paginati e deduplicati per percorso. La classificazione qui sotto è semantica e basata sui percorsi e sui contenuti rappresentativi verificati; non equivale a una revisione riga per riga di ogni documento storico.

### 3.1 Identità visibile — da aggiornare selettivamente

Riferimenti rappresentativi:

- `README.md`, `CONTRIBUTING.md`.
- `docs/VISION.md`, `docs/ARCHITECTURE.md`, `docs/README.md`, `docs/ROADMAP.md`.
- `docs/CHATGPT_SYSTEM_PROMPT.md`, `docs/CHATGPT_PROJECT_INSTRUCTIONS.md`.
- README di `apps/`, `integrations/`, `packages/`, `scripts/` e `coordination/`.

Questi sono i candidati per la fase di identità documentale. La formulazione dovrà chiarire la continuità «Segretar IA, precedentemente Termoose» senza far credere che repository, runtime o identificatori tecnici siano già stati rinominati.

### 3.2 Identificatori tecnici — da preservare

Esempi confermati:

- `KAI_ROUTER_KEY`, `kai_router`, `kai-router`, `config/providers/kai_router.example.json`.
- Package Python `apps.router` e `coordination.worker`.
- Percorsi, moduli, variabili d'ambiente, profili e nomi di servizio usati da script, test e configurazioni.

Questi riferimenti non vanno sostituiti per somiglianza lessicale. In particolare, Kai non è l'assistente implementato nel runtime corrente: il nome è usato per il router/provider storico e per artefatti recuperati. Una rinomina indiscriminata rischierebbe di rompere entrypoint, test, configurazioni o compatibilità locali.

### 3.3 Riferimenti infrastrutturali — da aggiornare solo al cutover

- URL `github.com/FrancescoCognome/termoose`.
- Badge e link GitHub Actions.
- Branch, PR, riferimenti a commit, workflow e documenti incrociati.
- Remote Git e riferimenti del repository pubblico selettivo.

La presenza di 180 branch e 108 PR rende inopportuno aggiornare questi riferimenti prima di avere deciso lo slug e il momento della transizione. Le PR stacked devono essere riconciliate senza retarget automatici.

### 3.4 Dipendenze esterne — non rinominare

- TermSearch mantiene il proprio repository e ciclo di rilascio.
- Goose, Mercury Agent e HarnessMM sono progetti esterni distinti.
- I loro nomi, repository, versioni e pin devono restare quelli delle rispettive fonti upstream.

La nuova identità del progetto non trasferisce la proprietà né il ciclo di vita di queste dipendenze.

### 3.5 Evidenza storica — conservare

- `archive/recovered-2026-11-22/` contiene 17 voci, incluse snapshot e wrapper storici come `kai.sh`.
- Audit datati, report, decisioni superate e nomi di branch documentano la provenienza.

Non vanno riscritti per uniformare il lessico. Dove serve, si aggiungerà un riferimento esplicativo al nuovo nome, senza alterare la denominazione originale della fonte.

### 3.6 Deployment e dati locali — fuori dal perimetro GitHub

Il repository contiene riferimenti a Termux, percorsi e configurazioni storiche, ma non fornisce una prova aggiornata dello stato del dispositivo. Nessun percorso, processo, servizio, shortcut o configurazione locale è stato verificato in questa tranche. Questi elementi richiedono un inventario locale separato e autorizzazione specifica prima di qualsiasi modifica.

## 4. Debito organizzativo osservato

### 4.1 Documentazione cresciuta più rapidamente della review

Sulla linea #192:

- Albero: 392 voci.
- Documenti Markdown sotto `docs/`: 133.
- Manifest: 133 percorsi.
- Catalogo: 133 record, senza voci non classificate.
- Review sostanziale ancora pendente: **111 record**.
- Contenuti effettivamente revisionati: 2.
- Scritti o riconciliati: 4.
- Distillati: 14.
- Sostituiti da fonte canonica: 2.

La classificazione nominale completa non significa che tutti i documenti siano stati letti e verificati semanticamente. La maggioranza resta in attesa di review sostanziale. Questo è debito reale, ma non giustifica cancellazioni: prima occorre consolidare le fonti canoniche.

### 4.2 Confini di directory non sempre immediati

- `deployment/` contiene otto bundle JSON versionati del TAB Read-Only Auditor.
- `deploy/` contiene invece le procedure e la struttura target per il deployment Termux. I due percorsi hanno funzioni diverse, ma i nomi sono facilmente confondibili.
- `schemas/` contiene lo schema specifico dell'output TermSearch; `packages/contracts/v1/` contiene contratti interoperabili più generali. Non sono duplicati dimostrati, ma la responsabilità va documentata meglio.
- `coordination/worker/` ospita sia il PR verifier del percorso attuale sia componenti legacy inbox/claim/Goose. Il README del worker distingue già i due insiemi, ma il confine fisico e gli import meritano una verifica prima di qualsiasi spostamento.
- `archive/recovered-2026-11-22/` è correttamente separato dal codice mantenuto e va preservato.
- La documentazione principale è ancora in larga parte piatta sotto `docs/`; le sottodirectory `architecture/` e `decisions/` contengono soltanto README di ambito. La linea #175–#192 ha iniziato a creare aree tematiche per TAB, TermSearch e Second Brain.

Questi rilievi sono candidati a una successiva tranche strutturale, non motivi per spostare subito i file.

### 4.3 Baseline e PR non allineate

- `main` non contiene ancora il catalogo introdotto da #175.
- La catena #175 → #192 è una sequenza documentale coerente ma non integrata.
- #181 è una linea di codice separata, anch'essa non integrata, con review di sicurezza indipendente ancora pendente secondo la sua descrizione.
- Numerose PR più vecchie restano aperte e draft, anche quando descrivono percorsi superati o componenti non più prioritari.

La nuova baseline non dovrà essere ottenuta unendo in blocco tutte le PR aperte. Dovrà selezionare i componenti effettivamente necessari e verificare ogni dipendenza sulla base scelta.

## 5. Decisione architetturale raccomandata

| Opzione | Effetto sul debito osservato | Valutazione |
|---|---|---|
| Rinominare subito il repository esistente | Cambia lo slug ma non risolve PR, documentazione, struttura o baseline | Prematuro |
| Creare un terzo repository | Richiede trasferimento selettivo, nuova CI, riferimenti e riconciliazione della cronologia; il vecchio repository resta comunque da gestire | Non giustificato dalle evidenze attuali |
| Riorganizzare in-place e rinominare lo slug solo dopo | Conserva cronologia e provenienza, permette una baseline selettiva e separa pulizia da cambio identità | **Raccomandato** |

La soluzione raccomandata è quindi:

1. mantenere `FrancescoCognome/termoose` come fonte di verità durante la transizione;
2. costruire una baseline autonoma da `main`, selezionando codice e documenti necessari invece di trascinare tutta la catena storica;
3. riconciliare manifest, catalogo, indici, test e CI sulla baseline selezionata;
4. mantenere i branch storici finché non è stata verificata la loro provenienza e l'eventuale contenuto unico;
5. valutare lo slug `segretar-ia` soltanto dopo la stabilizzazione e una verifica completa dei riferimenti infrastrutturali;
6. mantenere `termoose-public` indipendente e selettivo.

La raccomandazione non equivale a una decisione già ratificata sullo slug definitivo. Non viene creato un nuovo repository e non viene rinominato alcun repository in questa tranche.

## 6. Stato M1 e limiti

**M1 è completato per il perimetro GitHub strutturale e infrastrutturale**, includendo entrambi i repository, alberi, branch, PR, baseline e riferimenti indicizzati.

Restano esplicitamente fuori:

- revisione semantica riga per riga di tutti i 146 file individuati;
- verifica del checkout, dei remote e dei percorsi effettivi su Termux;
- inventario di processi, servizi, shortcut e configurazioni locali;
- decisione finale sullo slug e sulla data del cutover.

La ricerca testuale individua i file da classificare ma non autorizza una sostituzione automatica. Il conteggio dei file corrispondenti non è un conteggio delle singole occorrenze.

## 7. Attività successive

1. **M2 — Identità documentale:** aggiornare in modo coordinato i punti di ingresso e le fonti correnti, mantenendo la continuità storica e gli identificatori tecnici.
2. **Baseline selettiva:** definire un branch autonomo da `main` con i componenti indispensabili; confrontare le PR di sviluppo senza merge massivi.
3. **H1/H2 — Review e consolidamento documentale:** completare la review sostanziale del catalogo, poi distillare o archiviare soltanto i documenti con provenienza e link verificati.
4. **H3/H5 — Struttura e codice:** tracciare consumer e import prima di separare il worker attuale dai moduli legacy o spostare schemi e bundle.
5. **M3 — Slug GitHub:** pianificare la rinomina soltanto dopo la baseline e la mappa dei riferimenti.
6. **M4/M5 — Identificatori e dispositivo:** trattare package, API, percorsi e runtime separatamente, con test e autorizzazione locale.

Nessuna di queste attività apre polling, dispatch, esecuzione remota, Goose o altri gate di sicurezza. Nessuna CI Linux certifica Termux o Android.

## 8. Provenienza della rilevazione

- `main` @ `5253d54e89f94676f5a09c75c7450254cd121b00`.
- PR #175: <https://github.com/FrancescoCognome/termoose/pull/175>.
- PR #181: <https://github.com/FrancescoCognome/termoose/pull/181>.
- PR #187–#192: <https://github.com/FrancescoCognome/termoose/pull/187>, <https://github.com/FrancescoCognome/termoose/pull/188>, <https://github.com/FrancescoCognome/termoose/pull/189>, <https://github.com/FrancescoCognome/termoose/pull/190>, <https://github.com/FrancescoCognome/termoose/pull/191>, <https://github.com/FrancescoCognome/termoose/pull/192>.
- Repository pubblico selettivo: <https://github.com/FrancescoCognome/termoose-public>.

La rilevazione è una fotografia GitHub del 19 dicembre 2026. Branch, PR, commit e CI possono cambiare; devono essere riletti prima di ogni operazione successiva.
