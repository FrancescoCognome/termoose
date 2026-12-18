# Audit privacy e segreti del repository — 18 dicembre 2026

**Stato:** audit API-limited completato; non è una certificazione di assenza di segreti.  
**Repository:** `FrancescoCognome/termoose` (pubblico).  
**Base osservata:** `main` a `5253d54e89f94676f5a09c75c7450254cd121b00`.  
**Modalità:** sola lettura durante la raccolta; nessun file, branch, PR o setting preesistente è stato modificato. Questo documento è l'unico artefatto aggiunto dall'attività.

## 1. Risultato sintetico

Non è stata confermata la presenza di token operativi, API key, password, chiavi private o credenziali effettive nei contenuti testuali esaminati.

Sono invece confermate esposizioni di metadati e dettagli locali già presenti nel repository:

| Gravità | Categoria | Posizione | Valutazione |
|---|---|---|---|
| Media | Metadati di conversazione privata | `docs/CHAT_CHRONOLOGY_AUDIT_2026-11-27.md:102` | Identificativo di conversazione e timestamp preciso. Non è pubblicato il testo integrale della conversazione in quella riga. |
| Media | Metadati dell'export conversazioni | `docs/CHAT_EXPORT_AUDIT_2026-11-27.md:7,10,15,17` | Nome dell'archivio, timestamp dell'export/intervallo e identificativo di conversazione. L'archivio integrale è dichiarato esterno al repository. |
| Media | Percorso home Termux e alias shell | `docs/GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md:334` | Percorso locale della home e associazione a uno script personale. Non è una credenziale, ma rivela un dettaglio del dispositivo e dell'organizzazione locale. |
| Bassa | Percorso Android di memoria condivisa | `docs/TERMUX_BASELINE.md:34` | Percorso standard di memoria condivisa; non identifica da solo una directory privata o un account. |

**Nessun valore sensibile è riprodotto in questo rapporto.** Le posizioni sono riportate per consentire una revisione mirata.

È inoltre presente un archivio compresso non ancora ispezionato:
- `archive/recovered-2026-11-22/router-last-tested.py.gz`
- dimensione Git: 7.571 byte
- contenuto binario GZIP; il recupero testuale UTF-8 non è applicabile e l'ambiente di scansione non disponeva di un decompressore utilizzabile.

Questo archivio è un elemento **DA VERIFICARE**, non un segreto confermato.

## 2. Copertura effettivamente ottenuta

### Branch e alberi Git

- Enumerati **164 branch** tramite le pagine dell'API GitHub.
- I 164 branch avevano 164 SHA HEAD distinti al momento della lettura.
- Recuperati gli alberi ricorsivi di tutti i 164 HEAD; nessuna risposta indicava un albero troncato.
- Le dimensioni degli alberi variavano da 47 a 317 file.
- Albero di `main`: 298 blob; nessun file oltre 1 MB. Il controllo dei pointer Git LFS non è stato eseguito in modo esaustivo.
- Nell'albero di `main` l'unico file con estensione da archivio/binario rilevato era il GZIP indicato sopra.
- Inventariati anche i due branch storici `work/*` e i branch `tab/inbox/*` / `tab/claims/*`. Il manifest JSON del task presente nei due branch TAB non ha prodotto riscontri nei pattern per credenziali, email, path Termux o IP privati.

**Limite:** l'inventario degli alberi prova quali file erano presenti nei singoli HEAD, non che il contenuto di ogni blob di ogni branch sia stato scaricato e analizzato. La lettura completa dei contenuti di tutti i blob di tutti i branch non è stata possibile tramite gli strumenti GitHub disponibili.

### Pull request e commenti

- Recuperate **165 PR** tramite la funzione di listing disponibile.
- Ottenuti e analizzati i diff disponibili per tutte le 165 PR; la raccolta include PR aperte, chiuse e integrate.
- Analizzati anche **167 commenti di conversazione** restituiti dal connettore: nessun riscontro nei pattern di credenziali, chiavi, email o path Termux.
- Le occorrenze del percorso home Termux nei diff sono ripetizioni dello stesso dettaglio documentale, non percorsi locali aggiuntivi.
- I diff sono snapshot aggregati rispetto alla base della PR: non sostituiscono la scansione separata di ogni versione intermedia di ogni commit.

**Limite:** non sono stati ottenuti tutti i commenti inline di review e i relativi allegati; il conteggio 167 riguarda i commenti di conversazione restituiti dall'azione disponibile.

### Cronologia e metadati dei commit

- Enumerati i **250 commit raggiungibili da `main`** tramite le pagine API disponibili.
- Esaminati i campi author/committer: gli indirizzi presenti erano indirizzi GitHub noreply; nessuna email personale è stata confermata.
- Non sono stati recuperati i contenuti completi di ogni versione storica di ogni blob raggiungibile da tutti i branch.

### Ricerca testuale e pattern

Sono stati controllati i contenuti dei documenti più esposti e i diff PR con pattern per:
- token GitHub e PAT;
- chiavi AWS;
- chiavi OpenAI, Google, Slack, Stripe, GitLab, npm e PyPI;
- JWT e stringhe Bearer ad alta entropia;
- header di chiavi private;
- assegnazioni di token, API key, password e secret;
- URL con credenziali incorporate;
- email, IP privati e percorsi locali Termux.

Risultati e falsi positivi:
- Nessun token GitHub, PAT, AWS, OpenAI, Google, Slack, Stripe, GitLab, npm o PyPI confermato nei diff PR esaminati.
- Nessun JWT operativo o URL con credenziali incorporate confermato.
- I 31 marker di chiave privata rilevati nei diff erano in test che costruiscono fixture sintetiche o verificano la redazione; non è stato trovato materiale di chiave privata effettivo.
- Le 32 occorrenze email nei diff erano indirizzi di test nei domini riservati `example.invalid` e `example.com`.
- Le assegnazioni che somigliavano a secret erano letture da file token, prompt nascosti, provider di credenziali o fixture di test; non valori di credenziali inseriti nel sorgente.
- I pattern numerici generici producono molti falsi positivi su date, timestamp, hash, numeri di riga e identificativi CI; non sono stati classificati come numeri telefonici senza un contesto coerente.

La ricerca GitHub indicizzata è limitata al branch predefinito. I risultati per prefissi di token e chiavi erano definizioni di scanner, regex e fixture di test, non credenziali operative.

## 3. API e contenuti non disponibili

Le seguenti verifiche non sono state completate:
1. Decompressione e scansione di `router-last-tested.py.gz`.
2. Scansione integrale di ogni blob storico di ogni commit non raggiungibile da `main`, incluse versioni intermedie sovrascritte o rimosse.
3. Scansione byte-per-byte di tutti i blob nei 164 branch: sono stati inventariati tutti gli alberi, ma non scaricati tutti i contenuti.
4. Accesso alle API GitHub Secret Scanning e Code Scanning: gli endpoint non erano accessibili tramite il connettore in uso.
5. Commenti inline di review e allegati non restituiti dal listing dei commenti.
6. Nessun tag o release è risultato disponibile tramite gli endpoint di enumerazione consultati.

Questi limiti impediscono di concludere che l'intera storia Git sia priva di segreti.

## 4. Azioni consigliate

1. **Privacy documentale:** decidere se rimuovere o generalizzare l'identificativo e i timestamp della conversazione nelle due schede di audit e il percorso/alias locale nella documentazione Goose. La correzione dovrebbe conservare la provenienza tecnica senza esporre metadati non necessari.
2. **Archivio GZIP:** eseguire una scansione locale dell'archivio compresso con uno strumento che supporti GZIP e secret scanning; registrare solo esito, hash, categorie e posizioni, mai i valori.
3. **Verifica completa della storia:** se si desidera una certificazione più forte, eseguire una scansione dedicata su un clone completo o Git bundle con tutti i riferimenti, includendo oggetti non raggiungibili ove recuperabili e tutti i commenti/review pertinenti.
4. **Credenziali:** non è emersa una credenziale operativa che giustifichi una rotazione automatica. Se il proprietario riconosce una credenziale reale nell'archivio non ispezionato o in una versione storica non coperta, deve revocarla/ruotarla senza inserirla in chat o nel repository.

## 5. Conclusione

**CONFERMATO:** il controllo dei 165 diff PR e dei contenuti testuali mirati non ha individuato credenziali operative; sono invece confermati i tre gruppi di metadati/dettagli locali a gravità media e il percorso standard a gravità bassa riportati nella tabella.

**DA VERIFICARE:** il GZIP e le versioni storiche dei blob non analizzate.

**Stato complessivo:** audit esteso ma API-limited, utile per triage e bonifica mirata; non certificazione di assenza di segreti nell'intera storia del repository.
