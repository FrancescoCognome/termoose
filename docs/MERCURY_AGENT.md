# Mercury Agent — agente personale complementare

**Stato:** REGISTRO

**Stato della dipendenza:** adottata come componente prevista dell'ecosistema Termoose.  
**Stato runtime:** non installata né verificata sul dispositivo in questa modifica.  
**Data della registrazione:** 18 dicembre 2026.  
**Repository upstream:** https://github.com/cosmicstack-labs/mercury-agent  
**Homepage:** https://mercuryagent.sh

## 1. Decisione e ruolo nel progetto

Termoose utilizzerà due agenti distinti e complementari:

- **Goose**: agente operativo orientato al lavoro tecnico e all'esecuzione di attività attraverso strumenti e workflow di sviluppo. Resta una componente effettiva del progetto.
- **Mercury Agent**: agente personale persistente, destinato all'interazione continuativa, alla memoria personale/progettuale, ai canali di comunicazione, alle attività pianificate e alle automazioni che l'utente deciderà di autorizzare.

Il rapporto è analogo, come modello d'uso, a quello tra Codex e Dots o tra Claude Code e Duet: due prodotti agentici distinti che l'utente può utilizzare per scopi diversi. Il parallelismo descrive la complementarità d'uso, **non** implica equivalenza tecnica, integrazione proprietaria, coordinamento gerarchico o dipendenza runtime reciproca.

Mercury non sostituisce Goose e Goose non è un supervisore obbligatorio di Mercury. Nessuno dei due è il processo padre dell'altro. Ciascuno conserva configurazione, memoria, ciclo operativo e permessi propri. L'utente sceglie quale agente utilizzare in base al compito.

## 2. Identità upstream e provenienza

| Campo | Valore osservato |
|---|---|
| Progetto | `@cosmicstack/mercury-agent` |
| Repository | `cosmicstack-labs/mercury-agent` |
| Versione nel `package.json` letto | `1.5.5` |
| Licenza dichiarata nel `package.json` | MIT |
| Runtime npm richiesto | Node.js `>=22.0.0` |
| Binario CLI | `mercury` |
| Entry point npm | `dist/index.js` |
| Dipendenza nativa opzionale | `better-sqlite3 ^12.9.0` |
| Provider | 15+ dichiarati nel README, inclusi Ollama, LM Studio e API OpenAI-compatible |
| Persistenza | SQLite/Second Brain nello storage privato predefinito documentato upstream |

I valori sono una fotografia del repository upstream consultato il 18 dicembre 2026, non un pin di installazione né una garanzia che la versione pubblicata su npm, il binario standalone e il branch prelevato coincidano. Prima dell'installazione occorre controllare release/tag, commit, pacchetto npm o checksum del binario scelto e licenza effettiva della distribuzione.

Il repository upstream e la relativa cronologia non vengono copiati o vendorizzati in Termoose.

## 3. Capacità rilevanti

La documentazione upstream descrive Mercury come runtime agentico persistente, non come semplice chatbot. Le capacità che motivano l'adozione sono:

### 3.1 Memoria personale persistente

- Memoria di lavoro, episodica e a lungo termine.
- Second Brain strutturato, conservato localmente in SQLite.
- Ricerca full-text tramite FTS5 secondo l'architettura upstream.
- Estrazione e consolidamento automatico di preferenze, progetti e decisioni.
- Comandi e interfacce per consultare, mettere in pausa o cancellare la memoria.

Il **Second Brain di Mercury** è il sistema di memoria interno all'agente, documentato upstream come storage SQLite/FTS5 privato. È distinto dal **Second Brain / Knowledge Base di Segretar IA**, che è l'architettura di conoscenza governata del progetto, ed è distinto anche dalla memoria di Goose. Non si presume che i sistemi condividano dati, schema, retention, storage o permessi. Qualsiasi sincronizzazione futura richiede un contratto esplicito, un perimetro di dati e una valutazione privacy.

### 3.2 Interazione multicanale

Il README upstream elenca CLI, Mercury Desktop, app native iOS/Android e canali Telegram, WhatsApp, Discord, Slack e Signal (con differenze tra funzionalità integrate e plugin). La disponibilità dichiarata di una piattaforma o di un canale non dimostra che sia già configurato nel progetto Termoose.

Per il primo utilizzo si dovrà scegliere il canale minimo necessario, senza abilitare indiscriminatamente endpoint remoti o bot pubblici.

### 3.3 Modelli e provider

Il progetto dichiara provider multipli, tra cui Ollama, LM Studio e endpoint OpenAI-compatible, oltre a provider cloud. Questo consente di valutare il riuso dei servizi di inferenza già presenti nell'ecosistema Termoose, ma non prova la compatibilità end-to-end con ogni endpoint, modello, formato di tool calling o profilo di routing.

La configurazione del provider dovrà essere separata per agente. Non condividere token o credenziali tra processi se non strettamente necessario. Gli endpoint locali devono rimanere loopback quando non è richiesta un'esposizione controllata.

### 3.4 Automazione e attività in background

Mercury documenta scheduler/cron, heartbeat, sub-agenti e Mercury Bots. Sono capacità potenti ma anche superfici di autonomia aggiuntive.

**Non sono autorizzate automaticamente dall'adozione della dipendenza.** Scheduler, heartbeat proattivo, bots persistenti, delega autonoma, plugin con effetti esterni e accesso remoto resteranno disabilitati o non configurati fino a una valutazione specifica e a un'autorizzazione esplicita.

### 3.5 Strumenti e accesso al sistema

Il runtime comprende strumenti per filesystem, shell, Git, web, MCP e plugin. L'esistenza di un sistema di permessi applicativo non equivale a una sandbox del sistema operativo e non riduce automaticamente i privilegi dell'UID Termux.

Mercury deve essere trattato come codice agentico capace di operare con i privilegi del processo che lo esegue. Workspace, prompt, allowlist applicative e directory di lavoro non sono confini OS.

## 4. Piattaforma Termux e requisiti

L'upstream dichiara supporto Android/Termux nella documentazione del progetto. L'architettura upstream cita esplicitamente Termux nelle scelte di concorrenza e gestione della memoria. Questo rende Termux una piattaforma prevista, ma non certifica la compatibilità della specifica installazione Termoose, del dispositivo, di ogni plugin o di ogni dipendenza nativa.

Due percorsi upstream vanno tenuti distinti:

1. **Installazione npm:** richiede Node.js 22 o superiore. Il `preinstall` di `package.json` rifiuta Node sotto la versione 22.
2. **Binario standalone:** il README lo descrive come installabile senza Node.js; occorre verificare che esista un artefatto adatto ad Android/Termux e che ABI, architettura e librerie siano compatibili. Non presumere che un binario Linux desktop sia eseguibile su Android.

Il package dichiara `better-sqlite3` come dipendenza opzionale nativa. La sua installazione/build su Termux va verificata; non è corretto dedurre che il percorso npm sia privo di dipendenze native solo perché la dipendenza è opzionale. L'architettura menziona anche `sql.js`, ma il fallback effettivamente usato e le condizioni che lo attivano vanno confermati nel codice della release scelta.

### Verifiche locali ancora necessarie

- versione e provenienza di Node.js, se si sceglie npm;
- ABI Android/Termux e architettura del binario, se si sceglie il pacchetto standalone;
- installazione e caricamento del modulo SQLite nativo o fallback;
- avvio CLI e completamento di una conversazione minimale;
- persistenza, riavvio e integrità del database;
- comportamento in background, limiti energetici Android e riavvio del processo;
- provider OpenAI-compatible verso il router Termoose;
- uso di RAM/CPU e limiti di concorrenza sul dispositivo reale;
- uninstall/backup/restore e percorso dei dati.

Nessuna di queste prove è stata eseguita in questa modifica documentale.

## 5. Sicurezza: configurazione iniziale prudente

La policy upstream descrive modalità di approvazione dei comandi e accesso ai file. In particolare, la documentazione distingue una corsia argv per un sottoinsieme ristretto di comandi read-only e una corsia che, dopo approvazione, può eseguire attraverso la shell della piattaforma con l'ambiente del daemon.

Conseguenze per Termoose:

1. mantenere attiva la modalità di approvazione interattiva equivalente ad **Ask Me**;
2. non abilitare **Allow All**, approvazioni persistenti generalizzate o elevazioni automatiche;
3. non concedere inizialmente accesso all'intera home Termux: usare una workspace dedicata e dati sintetici;
4. non esporre dashboard, daemon o canali a reti esterne durante il collaudo iniziale;
5. non configurare bot pubblici, amministratori remoti o dispositivi accoppiati non necessari;
6. non installare skill, plugin o MCP remoti senza revisione di sorgente, permessi e provenienza;
7. non trasferire credenziali del router, GitHub, Android bridge o altri servizi ai processi Mercury senza necessità dimostrata;
8. mantenere disabilitati scheduler, heartbeat, Mercury Bots e sub-agenti nella prima fase di verifica;
9. non attribuire al permission manager proprietà di isolamento OS: processi con lo stesso UID Termux possono conservare accesso alle risorse dell'utente;
10. non collegare Mercury al dispatcher TAB né autorizzarlo a consumare task GitHub.

La policy Mercury e i gate TAB sono indipendenti. Un'approvazione concessa all'interno di Mercury non deve modificare policy locali TAB, gate Goose, autorizzazioni Android o capability di pubblicazione.

### Nota sulla documentazione di sicurezza upstream

Il file upstream `SECURITY.md` letto il 18 dicembre 2026 riporta nella tabella delle versioni supportate `1.3.x (latest)`, mentre il `package.json` sul branch esaminato dichiara `1.5.5`. È un'incoerenza documentale da chiarire prima di fare affidamento sulla matrice di supporto. Non significa di per sé che la release sia vulnerabile, ma impone di verificare advisory, changelog e release effettivamente distribuita.

## 6. Confini con Goose e con Termoose

| Area | Goose | Mercury Agent | Regola di convivenza |
|---|---|---|---|
| Ruolo | Agente operativo per attività tecniche e tool execution | Agente personale persistente e multicanale | Due agenti autonomi e complementari |
| Ciclo di lavoro | Sessioni orientate al compito | Conversazioni persistenti, memoria e attività pianificate | Nessun coordinamento gerarchico implicito |
| Memoria | Contesto e configurazione propri | Second Brain SQLite proprio | Nessuna sincronizzazione implicita |
| Modelli | Può usare provider/router configurati per Goose | Supporta provider multipli, incluso OpenAI-compatible | Configurazioni e segreti separati |
| Strumenti | Estensioni e tool Goose | Tool, skill, plugin, MCP, shell e filesystem Mercury | Capability valutate separatamente |
| Background | Dipende dalla configurazione Goose | Scheduler, heartbeat, bots e daemon | Funzioni Mercury non attive per default |
| TAB | Percorsi Goose legacy/dormienti con gate specifici | Fuori dal bridge TAB | Mercury non riceve task remoti né privilegi TAB |

Termoose resta il progetto che documenta, configura e integra queste componenti. Non è un terzo agente che sostituisce Goose o Mercury.

## 7. Modello di integrazione progressivo

### Fase A — Registrazione e verifica statica

- registrare upstream, versione osservata, licenza e requisiti;
- esaminare release, changelog, dipendenze e security advisories;
- verificare i percorsi Termux documentati;
- definire una configurazione minima priva di canali remoti e automazioni;
- non installare né modificare il dispositivo in questa fase.

### Fase B — Installazione manuale e prova locale controllata

Solo dopo autorizzazione esplicita dell'utente:

- scegliere npm Node 22+ o un binario Android/Termux verificato;
- installare in modo ripetibile e annotare versione/tag/commit;
- usare workspace dedicata e dati sintetici;
- verificare CLI, provider locale, memoria, database e arresto;
- conservare log minimizzati, senza token o dati personali.

### Fase C — Uso personale controllato

Dopo esito positivo della fase B e decisione esplicita:

- abilitare un solo canale scelto;
- valutare memoria e retention;
- stabilire quali fonti Termoose possano essere lette;
- mantenere approvazioni interattive per shell, scrittura e azioni esterne;
- misurare risorse e affidabilità in background.

### Fase D — Integrazioni selettive

Ogni integrazione con router, knowledge base, calendario, servizi Android, MCP o altri componenti richiede una specifica separata con schema, autenticazione, scope, logging, revoca e test. Nessuna integrazione è implicita nell'installazione di Mercury.

Non è definita una fase di dispatch automatico GitHub→Mercury. TAB resta un percorso separato e soggetto ai propri gate.

## 8. Rischi e punti di attenzione

| Rischio | Impatto possibile | Mitigazione iniziale |
|---|---|---|
| Second Brain duplicato | Dati divergenti, retention e cancellazione non coordinate | Memorie separate; nessuna sincronizzazione iniziale |
| Doppia autonomia | Scheduler, bots e sub-agenti sovrapposti a Goose o TAB | Disabilitare automazioni fino a decisione esplicita |
| Permessi same-UID | Accesso a file e rete dell'utente Termux | Workspace limitata; nessuna falsa dichiarazione di sandbox |
| Dipendenze native | Installazione SQLite non riuscita su Android | Verifica ABI/build e fallback prima dell'uso |
| Consumo risorse | Pressione RAM, CPU, batteria e processi concorrenti | Limiti conservativi e misurazioni sul dispositivo |
| Canali remoti | Accesso non autorizzato o esposizione dati | Un solo canale, pairing e autenticazione verificati |
| Skill/plugin/MCP | Esecuzione di codice o accesso a servizi esterni | Revisione puntuale e permessi minimi |
| Versione/security policy discordanti | `package.json` dichiara 1.5.5, mentre `SECURITY.md` indica 1.3.x come ultima linea supportata | Non assumere che 1.5.5 sia coperta dalla policy pubblicata; chiedere chiarimento upstream e riverificare la release prima dell'installazione |

## 9. Criteri di accettazione per dichiarare Mercury operativo

Mercury potrà essere dichiarato installato solo con evidenza della procedura e della versione. Potrà essere dichiarato funzionante su Termux solo dopo test sul dispositivo.

Criteri minimi:

- [ ] release e commit/pacchetto identificati;
- [ ] licenza e provenienza verificate;
- [ ] percorso Termux installato senza workaround non documentati;
- [ ] CLI avviata e arrestata correttamente;
- [ ] provider scelto verificato con richiesta reale non sensibile;
- [ ] memoria persistente verificata dopo riavvio;
- [ ] permessi e directory effettive ispezionati;
- [ ] Ask Me attivo e Allow All disattivato;
- [ ] canali remoti e automazioni non necessarie disabilitati;
- [ ] consumo RAM/CPU osservato;
- [ ] procedura di backup e rimozione verificata.

## 10. Fonti upstream esaminate

Snapshot consultato il 18 dicembre 2026:

- [Repository Mercury Agent](https://github.com/cosmicstack-labs/mercury-agent)
- [README.md](https://github.com/cosmicstack-labs/mercury-agent/blob/main/README.md) — piattaforme, canali, installazione, provider e capacità.
- [ARCHITECTURE.md](https://github.com/cosmicstack-labs/mercury-agent/blob/main/ARCHITECTURE.md) — agent loop, memoria, permessi, scheduler, sub-agenti e scelte di concorrenza.
- [SECURITY.md](https://github.com/cosmicstack-labs/mercury-agent/blob/main/SECURITY.md) — Ask Me, corsie shell, approvazioni, accesso remoto e versioni supportate.
- [package.json](https://github.com/cosmicstack-labs/mercury-agent/blob/main/package.json) — versione, licenza, Node engine e dipendenze.

Commit upstream osservati durante la lettura: README `ba78c3150b745d9e92407a15e205e3dc3c4b4fba`, ARCHITECTURE `33e075ab6076ce81f674136a717e6a4baf54489b`, SECURITY `4b887da5f267e6252ae9de7f64c5b703cc4632cd`, package.json `f11d48f14f3fb0dc22c1c487148a4c2e2dfa964f`. I riferimenti a `main` sono link navigabili, non pin immutabili: usare gli SHA sopra per ricostruire esattamente lo snapshot analizzato.
