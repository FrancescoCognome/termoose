# Notex — disegno di integrazione Termux

**Ecosistema:** Segretar IA (precedentemente Termoose).

**Stato:** decisione architetturale approvata; pilot in progettazione/implementazione documentale. Nessuna installazione o modifica al dispositivo è stata eseguita.

## 1. Identità e confine

- Upstream: https://github.com/smallnest/notex
- Repository predefinito upstream: `master`
- Licenza dichiarata da GitHub: Apache-2.0
- `go.mod`: `go 1.25.0`
- README badge/prerequisiti: Go 1.23+ (incoerenza da risolvere)
- Ultimo push osservato: 2026-03-23
- Candidate master HEAD osservato il 2026-12-18: `be5469be6974376df9e9b24793b61407e1ec318a` (solo riferimento di audit, non pin approvato).
- Pin: non assegnato; fissare commit esatto dopo audit e build indipendente.

Notex è una dipendenza esterna autonoma, non un sottoprogetto di TermSearch e non codice vendorizzato in Segretar IA. Segretar IA contiene solo configurazione non segreta, adapter, contratti, test e procedure di deployment.

## 2. Decisioni approvate

| Area | Decisione |
|---|---|
| Host | Termux nativo su Android |
| Processo | Servizio Notex indipendente |
| Bind | Solo `127.0.0.1` |
| Provider LLM | Router/provider gestiti da Segretar IA |
| Credenziali | Iniettate da Segretar IA; mai salvate nel checkout Notex |
| Dati | Directory persistente privata fuori da Git |
| Database | SQLite applicativo solo dopo verifica reale delle modalità di persistenza upstream |
| Vector store | Non assumere persistenza/semantica: audit obbligatorio |
| Container | Nessun Docker/PRoot nel percorso scelto |
| Porta | Non assegnata; verificare socket live prima di prenotarla |

## 3. Preflight del dispositivo Termux — 18 dicembre 2026

Evidenza riportata dall'utente dal terminale Termux principale; raccolta in sola lettura, senza installazioni o modifiche:

| Controllo | Osservazione | Interpretazione |
|---|---|---|
| Architettura | `aarch64` | Ambiente Android ARM64 |
| Go | Comando `go` assente | Toolchain non installata; build locale non eseguita |
| Storage | 458 GB totali, 415 GB usati, 42 GB disponibili (91%) | Spazio disponibile, ma evitare installazioni non prioritarie e verificare il margine prima del build |
| Socket TCP | `ss -ltnp` restituisce `Cannot open netlink socket: Permission denied` | Inventario delle porte non disponibile con i permessi correnti; non equivale a una scansione vuota |

Il preflight non assegna una porta a Notex e non dimostra l'assenza di conflitti. La verifica delle porte resta un gate futuro, da eseguire con un metodo compatibile con i permessi Termux. L'assenza di Go non è un blocco progettuale: l'installazione della toolchain è rinviata fino alla decisione di avviare il pilot.

**Priorità corrente:** consolidamento documentale e progettazione. Nessuna installazione di Go/Notex, clone upstream, build o modifica al dispositivo è autorizzata o richiesta da questo preflight. Il checkout principale `$HOME/termoose` resta intatto.

## 4. Ispezione upstream e blocchi

L'ispezione del repository `smallnest/notex` ha evidenziato:

1. **Build riproducibile non ancora dimostrata.** `go.mod` contiene `replace github.com/smallnest/langgraphgo => ../../`. Un clone isolato non deve dipendere da una directory arbitraria fuori dal repository. Occorre identificare la revisione LangGraphGo prevista e sostituire la direttiva con una dipendenza versionata o un workspace documentato e riproducibile.
2. **Versione Go incoerente.** `go.mod` richiede Go 1.25.0, mentre il README indica Go 1.23+. Verificare toolchain Termux e dipendenze native effettive prima di fissare la versione.
3. **Autenticazione non adatta a un adapter locale headless.** Le API esterne `/api/v1` usano `HashID`; la documentazione descrive il recupero del valore dopo login OAuth. Non esiste un token di servizio dedicato documentato. Non abilitare test mode o OAuth cloud come workaround di produzione. Progettare una patch minimale single-user con token locale dedicato, confronto costante e rotazione, oppure un reverse proxy autenticato che non esponga le route non necessarie.
4. **Esposizione di rete.** Il default `SERVER_HOST=0.0.0.0` deve essere sovrascritto con `127.0.0.1`. Nessun tunnel o accesso LAN.
5. **RAG da verificare criticamente.** Il codice esaminato in `backend/vector.go` dichiara `docs []schema.Document`, accumula i chunk in memoria e usa matching lessicale/carattere in `SimilaritySearch`. La configurazione dichiara opzioni SQLite e un nome `EmbeddingModel`, ma il percorso ispezionato non dimostra un indice vettoriale persistente né embedding semantici. Il progetto non va presentato come RAG equivalente a NotebookLM finché non supera test di retrieval, riavvio e citazioni.
6. **Provider speciali.** Il codice contiene percorsi specifici per Gemini e altri provider per alcune trasformazioni, immagini e contenuti multimediali. Devono essere disabilitati nel pilot o instradati esplicitamente tramite provider autorizzati da Segretar IA. Vietati fallback cloud silenziosi.
7. **Importazione URL e documenti.** Le URL fornite come fonti e i documenti caricati sono input non attendibili. Validare schema/host, bloccare loopback e reti private per fetch URL, limitare dimensioni/tempo/tipi, e trattare prompt injection nei documenti come contenuto non attendibile.

## 4. Architettura runtime

```text
Segretar IA agents / future MCP tools
              |
              v
     integrations/notex/
     Python HTTP adapter
     - auth token injection
     - schema validation
     - timeouts / size limits
     - source-reference normalization
              |
              v
       127.0.0.1:<unassigned>
          Notex HTTP API
              |
       +------+------+
       |             |
   Notebook API   RAG/chat
       |             |
   SQLite data   current upstream retrieval
       |             |
       +------ Notex process ------+
                                  |
                                  v
                      Segretar IA OpenAI-compatible
                      router/provider endpoint
```

Notex non deve connettersi direttamente a llama-server, Groq o altri provider. Il router Segretar IA resta il solo punto di policy e credential injection. L'endpoint OpenAI-compatible esatto e il formato `OPENAI_BASE_URL` devono essere verificati con un test reale: il router attuale documenta Chat Completions, ma non si assume supporto a embeddings o endpoint speciali.

## 5. Configurazione target (schema, non file operativo)

Variabili previste, da verificare contro il parser upstream:

- `SERVER_HOST=127.0.0.1`
- `SERVER_PORT=<assegnare dopo port audit>`
- `OPENAI_API_KEY=<token locale router Segretar IA>`
- `OPENAI_BASE_URL=<endpoint compatibile Segretar IA verificato>`
- `OPENAI_MODEL=<alias accettato dal router Segretar IA>`
- `VECTOR_STORE_TYPE=sqlite` solo se i test dimostrano che il backend selezionato persiste davvero gli indici
- `SQLITE_PATH=<directory dati privata>`
- `STORE_TYPE=sqlite`
- `STORE_PATH=<directory dati privata>`
- `JWT_SECRET=<segreto casuale generato localmente>`

Il file `.env` vive fuori da Git, con permessi restrittivi. Non utilizzare valori demo upstream, non salvare segreti in file di esempio e non abilitare provider Google/Gemini/GLM/ZImage nel pilot.

## 6. Layout dati Termux candidato

Percorsi da convalidare contro il deployment Termux effettivo prima della creazione:

```text
$HOME/.local/opt/termoose-deps/notex/<pinned-revision>/  # sorgente/build
$HOME/.local/share/termoose/notex/                      # database, upload, indici
$HOME/.config/termoose/notex.env                        # segreti e config privata
$PREFIX/var/log/termoose/notex/                         # log
```

Non mettere documenti, database, upload, log, token o modelli nel repository Git. Backup e restore devono includere tutti i database e gli upload necessari, con Notex arrestato o snapshot coerente.

## 7. Adapter Segretar IA

Percorso previsto: `integrations/notex/`.

Responsabilità:
- client HTTP standard library, senza dipendenze non necessarie;
- base URL fissa su loopback, non controllabile dal contenuto del task;
- token iniettato da secret provider locale;
- allowlist di metodi e route;
- timeout, limiti request/response e gestione errori;
- operazioni notebook/source/chat/transform solo dopo conferma del contratto upstream;
- conservazione di source ID, source name, URL e riferimenti restituiti;
- nessuna operazione di delete/export pubblico esposta ai tool agentici nella prima versione.

Non esporre l'intero client Notex come shell o URL arbitraria.

## 8. Sequenza di implementazione

### Fase 0 — upstream pin e build gate
- Leggere il commit upstream corrente e fissarlo nel manifest.
- Risolvere il replace locale LangGraphGo senza dipendenze fuori dal clone.
- Verificare Go 1.25.0 su Termux e dipendenze CGO/native.
- Eseguire `go test ./...`, `go vet ./...`, `go build`.
- Verificare l'avvio con data directory esterna al checkout.

**Gate:** build e test riproducibili da clone pulito su Termux.

### Fase 1 — hardening e auth
- Loopback only.
- Token di servizio single-user, generato localmente, revocabile/ruotabile.
- Nessun OAuth, test mode o public notebook nel profilo production.
- Disabilitare endpoint pubblici e provider non approvati.
- Test accesso non autorizzato/autorizzato.

**Gate:** API non accessibile senza token e non esposta oltre loopback.

### Fase 2 — prova LLM tramite Segretar IA
- Configurare il provider OpenAI-compatible tramite router Segretar IA.
- Confermare il formato base URL, alias modello e auth.
- Verificare se Notex richiede solo chat o anche embeddings.
- Verificare trasformazioni che bypassano il provider principale.
- Nessun provider autonomo o fallback implicito.

**Gate:** chat e sintesi passano esclusivamente dal router Segretar IA; le capacità non supportate sono disabilitate.

### Fase 3 — verifica RAG e persistenza
- Importare fixture sintetiche in italiano e inglese.
- Verificare retrieval lessicale e semantico separatamente.
- Verificare citazioni/source IDs e risposta "non trovato".
- Riavviare il processo e verificare fonti, indici e conversazioni.
- Misurare RAM, latenza e dimensione dati.
- Non dichiarare RAG semantico se upstream continua a usare solo matching in memoria.

**Gate:** retrieval ripetibile, citazioni corrette e persistenza dimostrata; altrimenti limitare la descrizione funzionale o valutare un'estensione RAG separata.

### Fase 4 — adapter HTTP
- Client, modelli e error mapping in `integrations/notex/`.
- Test unitari con server finto.
- Test integrazione contro Notex locale.
- Nessuna chiamata a API destructive o pubbliche nell'API agentica iniziale.

### Fase 5 — MCP e TermSearch
- Esporre tool MCP strettamente tipizzati dopo stabilizzazione adapter.
- Importare in Notex dossier TermSearch selezionati, preservando URL e provenienza.
- Non trasferire automaticamente ogni risultato di ricerca.
- Valutare invio di note consolidate a SiYuan/Second Brain solo con policy esplicita.

## 9. Criteri di accettazione del pilot

- [ ] commit upstream fissato e licenza archiviata;
- [ ] build riproducibile su Termux da clone pulito;
- [ ] nessuna dipendenza locale `../../` non risolta;
- [ ] servizio vincolato a `127.0.0.1`;
- [ ] token locale dedicato, nessun accesso anonimo alle API private;
- [ ] segreti e dati fuori da Git;
- [ ] richieste LLM passano dal router Segretar IA;
- [ ] provider esterni speciali disabilitati o governati;
- [ ] upload e URL import protetti da limiti e policy SSRF;
- [ ] persistenza verificata dopo riavvio;
- [ ] retrieval e citazioni valutati con fixture;
- [ ] health check e rollback documentati;
- [ ] test adapter e schema superati.

## 10. Fuori ambito iniziale

- Migrare o riscrivere Notex in Python.
- Vendorizzare Notex dentro Segretar IA.
- Sostituire SiYuan o Second Brain.
- Abilitare condivisione pubblica, multi-tenant o OAuth cloud.
- Scaricare automaticamente modelli o avviare provider alternativi.
- Assegnare una porta prima del controllo live.
- Dichiarare equivalenza a NotebookLM prima del superamento dei gate RAG.
