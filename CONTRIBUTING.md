# Contribuire a Segretar IA

Questo repository è la fonte di verità per il codice sviluppato direttamente per Segretar IA. I progetti esterni mantengono repository e cicli di rilascio propri; integrarli tramite adapter, senza copiarne le sorgenti.

## Prima di intervenire

1. Leggere [struttura](docs/REPOSITORY_STRUCTURE.md), [architettura](docs/ARCHITECTURE.md), [decisioni](docs/DECISIONS.md) e [roadmap](docs/ROADMAP.md).
2. Identificare il componente mantenuto, la dipendenza esterna, lo snapshot storico o l'artefatto runtime coinvolto.
3. Per codice recuperato registrare provenienza, revisione, hash, licenza e modifiche locali.
4. Non assumere che uno script archiviato sia la versione distribuita.
5. Non inserire credenziali, dati personali, pesi, log privati, database, backup o configurazioni specifiche del dispositivo.

## Ambito e dimensione

- Una sola PR di sviluppo alla volta verso `main`; profondità massima delle PR impilate: 1.
- Budget indicativo per PR: 300 righe di codice oppure 400 righe di documentazione. Consolidamenti più ampi richiedono uno scope esplicito e motivato.
- Una PR deve affrontare un obiettivo coerente; separare refactoring strutturali e modifiche di comportamento.
- Non creare un documento se l'argomento ha già una fonte canonica.
- Ogni dipendenza esterna ha una voce in `deps/external-projects.yaml` e, al massimo, un documento di sintesi dedicato (≤300 righe).
- Ogni decisione usa un ID D progressivo e univoco; il testo della decisione resta entro 15 righe.

## Documentazione e provenienza

- Le fonti esterne devono avere data di verifica e collegamento alla fonte primaria.
- Se un dato upstream non è stato verificato, dichiararlo esplicitamente: non trasformare ipotesi o dichiarazioni in fatti.
- Non registrare stati volatili nei documenti mantenuti: SHA della head corrente, ID delle run CI, review in corso e stati transitori appartengono alla PR o all'issue.
- Aggiornare la fonte canonica, l'indice, il manifest e il catalogo quando cambia la struttura documentale.
- Le evidenze storiche vanno collocate in `docs/archive/`; non presentarle come stato operativo corrente.

## Workflow e responsabilità

- Lavorare su un branch dedicato e aprire una PR verso `main`; non modificare `main` direttamente.
- GPT prepara e implementa; Claude svolge la review e, quando previsto, il merge; GLM effettua audit indipendenti. Le responsabilità non sostituiscono i gate espliciti del piano.
- Nessun commento GitHub equivale all'autorizzazione del proprietario.
- Prima del merge: diff completo esaminato, thread risolti, test e CI completati con successo sulla head esatta.
- Usare merge commit quando richiesto dal piano; non usare squash o rebase se i commit storici devono restare raggiungibili.

## Toolchain e verifiche

Python e Node.js sono toolchain indipendenti. Aggiungere dipendenze soltanto al manifest/lockfile del componente interessato; motivare nuove dipendenze e pin.

Eseguire prima della PR:

```bash
python scripts/validate_repo.py
python -m unittest discover -s tests/docs -p "test_*.py" -v
```

Aggiungere test con fixture sintetiche per ogni nuova regola. La CI Linux non certifica Termux o Android e non deve accedere a dispositivi personali o credenziali operative.

## Runtime e deployment

Le modifiche runtime richiedono piano separato, preflight, backup, autorizzazione esplicita, verifica e rollback. Non eseguire deployment dal workflow CI. Polling, dispatch automatico, esecuzione remota e Goose restano disabilitati finché i relativi gate non siano verificati e approvati.

## Checklist PR

- [ ] Obiettivo, inclusioni, esclusioni e provenienza sono chiari.
- [ ] File, contenuti o comportamenti rimossi sono elencati e motivati.
- [ ] Nessun segreto, dato personale, peso, log o configurazione privata è incluso.
- [ ] Test, validatore e CI sono indicati con esito sulla head esatta.
- [ ] Indici, manifest, catalogo e documentazione sono aggiornati.
- [ ] Rischi, limiti residui, impatto runtime e rollback sono esplicitati.
