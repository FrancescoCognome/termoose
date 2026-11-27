# LanguageTool — valutazione per Termoose

**Stato:** [PROPOSTA] — candidato per valutazione self-hosted; nessuna installazione o integrazione runtime confermata.  
**Data della scheda:** 26 novembre 2026  
**Upstream:** https://github.com/languagetool-org/languagetool

## 1. Ruolo previsto

LanguageTool è un motore specialistico di proofreading: rileva errori ortografici, grammaticali e alcuni problemi di stile/punteggiatura, restituendo corrispondenze e suggerimenti. Non è un LLM, un agente, un traduttore o un sistema di revisione semantica/fattuale.

Nel perimetro Termoose va trattato come **servizio indipendente e opzionale**, riutilizzabile da componenti diverse attraverso un'interfaccia esplicita. Non va accoppiato per principio a Goose, al router, a TermSearch o a un particolare modello. I chiamanti decidono quali testi sottoporre al controllo e cosa fare dei risultati.

Possibili casi d'uso da validare:
- controllo di testi scritti direttamente dall'utente;
- controllo finale, facoltativo, di bozze generate da un modello;
- proofreading di documenti o contenuti prima dell'invio;
- controllo batch di file testuali, se emerge un'esigenza concreta.

Non sottoporre automaticamente codice, comandi shell, JSON, prompt, identificatori o documenti tecnici misti: il rischio di falsi positivi e di alterazione di contenuti letterali è elevato. Il testo originale deve restare intatto; le correzioni sono suggerimenti, mai modifiche automatiche non confermate.

## 2. Caratteristiche e limiti

- Software open source per proofreading, con supporto a numerose lingue e varianti.
- API HTTP: il server locale espone l'endpoint `POST /v2/check`; i client inviano testo e lingua e ricevono un risultato JSON con gli errori rilevati e le possibili sostituzioni.
- È disponibile anche un'interfaccia Java e una modalità command-line. La documentazione upstream raccomanda il server HTTP rispetto all'uso diretto della Java API nelle applicazioni.
- Il server self-hosted offre il motore base; le regole basate su AI descritte dalla documentazione upstream sono disponibili nel servizio cloud, non nel server locale.
- Il supporto italiano esiste, ma la copertura non va equiparata a quella delle lingue principali. La tabella upstream riferita a LanguageTool 6.6 (27 marzo 2025) riportava 141 regole XML e 3 regole Java specifiche per l'italiano. È un indicatore storico, non una misura completa della qualità: serve un benchmark con testi italiani reali e sintetici.
- La disponibilità di regole, lingue e funzionalità può cambiare tra release. La versione da adottare va scelta e registrata solo dopo aver verificato release, changelog e compatibilità.

## 3. Architettura candidata

**Prima scelta da testare: distribuzione standalone + server HTTP locale su Termux.**

1. Installare una distribuzione standalone ufficiale, evitando inizialmente una compilazione da sorgente.
2. Avviare il server Java come processo locale gestito da script Termoose.
3. Esporre l'API soltanto su loopback, senza `--public` e senza abilitare CORS se non serve.
4. Far comunicare i client tramite un adapter sottile HTTP; non incorporare Java o le dipendenze LanguageTool nei diversi runtime.
5. Tenere configurazione, porta e limiti in un profilo locale/versionabile senza segreti.

L'endpoint e la porta devono essere configurabili. La porta predefinita upstream è 8081, ma non va assunta libera: nella documentazione storica Termoose la porta 8081 era già assegnata a un server modello. La disponibilità attuale delle porte non è stata verificata. Scegliere una porta dedicata soltanto dopo l'inventario runtime.

La scelta di un processo sempre residente o avviato on-demand resta aperta. Su Android è preferibile misurare prima memoria, tempo di avvio e impatto sui modelli locali; un avvio on-demand può essere più prudente se la pressione RAM è significativa.

## 4. Requisiti preliminari

### Runtime

- Java 17 o superiore per LanguageTool 6.6 e versioni successive, secondo la documentazione upstream.
- Verificare che il pacchetto Java disponibile in Termux funzioni sul dispositivo e che la versione scelta di LanguageTool sia compatibile.
- La distribuzione standalone evita di dover compilare il progetto. Una build da sorgente richiederebbe anche Maven e spazio/tempo aggiuntivi; upstream segnala oltre 500 MiB per un clone completo e oltre 1.500 MiB di spazio, mentre un clone shallow riduce sensibilmente questi valori.
- Non è richiesto introdurre Docker o un ambiente PRoot: il candidato è un processo Java nativo nel runtime Termux.

### Risorse e operatività

- Misurare dimensione effettiva del pacchetto, heap Java, RAM residente, tempo di cold start e latenza per testi di diverse dimensioni.
- Non fissare preventivamente `-Xmx`: determinarlo con benchmark e tenendo conto della convivenza con llama.cpp e gli altri processi.
- Verificare comportamento con schermo spento, wake lock, arresto, riavvio e processi orfani secondo le convenzioni di deployment Termoose.
- FastText e il relativo modello di identificazione lingua sono componenti opzionali per migliorare il language detection; non sono prerequisiti per il primo test. Per il primo prototipo è preferibile indicare esplicitamente la lingua, ad esempio `it`.

### Sicurezza e privacy

- Il server deve ascoltare soltanto su loopback; non esporlo alla LAN o a Internet.
- Non usare l'opzione `--public`; non attivare CORS senza un client browser che ne abbia effettivamente bisogno.
- Non registrare nei log il testo inviato né le sostituzioni, perché possono contenere dati personali o contenuti riservati.
- Impostare timeout e limiti lato adapter; gestire errori, server non disponibile e testi troppo lunghi senza bloccare il flusso chiamante.
- Il self-hosting mantiene il testo sul dispositivo durante il controllo locale, a condizione che il client punti davvero all'istanza locale e che non siano introdotti proxy o fallback cloud impliciti.

## 5. Interfaccia applicativa proposta

La prima integrazione dovrebbe essere un adapter minimale, non un nuovo framework. Il contratto applicativo potrà normalizzare la risposta upstream in una struttura con:
- lingua effettivamente usata;
- testo originale o riferimento immutabile al testo controllato;
- per ogni match: offset, lunghezza, messaggio, identificativo regola/categoria e suggerimenti;
- metadati tecnici: versione server, durata, esito e codice errore.

I nomi e i tipi definitivi vanno derivati dalla risposta reale dell'API della versione scelta e documentati in uno schema versionato solo quando esiste un primo consumer concreto. L'adapter non deve applicare automaticamente le sostituzioni.

## 6. Piano di valutazione e implementazione

### Fase A — Verifica upstream e compatibilità

1. Individuare una release stabile e leggere changelog, requisiti, licenza e istruzioni del server.
2. Verificare versione Java installabile in Termux e architettura supportata.
3. Verificare dimensioni del pacchetto standalone e spazio disponibile.
4. Preparare una fixture di testi italiani: errori ortografici, accordi, punteggiatura, frasi corrette, nomi propri, termini tecnici e testo misto.

**Gate:** release e runtime compatibili; nessuna installazione ancora necessaria.

### Fase B — Prototipo isolato in Termux

1. Installare il pacchetto standalone in una directory dedicata e versionata.
2. Creare una configurazione minima e uno script di avvio/arresto, con porta esplicita e bind locale.
3. Verificare health/start/stop e chiamata `POST /v2/check` con `language=it`.
4. Verificare che il testo non venga inviato a servizi remoti e che i log non ne conservino il contenuto.

**Gate:** server ripetibile, raggiungibile solo localmente e arrestabile senza processi residui.

### Fase C — Benchmark e decisione

1. Misurare RAM, heap, cold start, latenza e throughput su input brevi, medi e lunghi.
2. Valutare precisione, richiamo e falsi positivi sul corpus italiano; separare errori reali, preferenze stilistiche e suggerimenti discutibili.
3. Verificare punteggiatura, nomi propri, lessico tecnico e testi con codice/markup.
4. Confrontare qualità e costo operativo con l'assenza di controllo e con eventuali alternative già disponibili.
5. Decidere se il servizio debba restare on-demand o residente.

**Gate:** utilità dimostrata e costo compatibile con le risorse del dispositivo.

### Fase D — Adapter Termoose

1. Individuare il primo consumer reale; non creare integrazioni speculative.
2. Implementare un adapter HTTP con timeout, gestione errori e normalizzazione dei match.
3. Aggiungere test con fixture sintetiche e test d'integrazione contro il server locale.
4. Rendere esplicita la policy: quali testi controllare, quali escludere e se/come mostrare i suggerimenti.
5. Prevedere fallback non bloccante quando LanguageTool non è disponibile.

**Gate:** un consumer indipendente usa l'adapter senza dipendere direttamente dall'implementazione Java.

### Fase E — Adozione o archiviazione

Promuovere la dipendenza da candidata ad adottata soltanto dopo test ripetibili, benchmark documentato, versione fissata, script di deployment/health/rollback e un consumer reale. In caso contrario mantenere la scheda come valutazione senza installazione permanente.

## 7. Decisioni ancora aperte

- Release esatta da fissare.
- Distribuzione standalone ufficiale e relativa dimensione.
- Versione Java effettivamente disponibile su Termux.
- Porta libera e politica di avvio.
- Heap e profilo di risorse.
- Primo consumer e tipologie di testo ammesse.
- Necessità reale di FastText o dati n-gram.
- Soglia di qualità minima per l'italiano.

## 8. Fonti upstream

- Repository e licenza: https://github.com/languagetool-org/languagetool
- Server HTTP locale: https://dev.languagetool.org/http-server
- README standalone e requisiti Java: https://github.com/languagetool-org/languagetool/blob/master/languagetool-standalone/README.md
- Lingue e copertura delle regole: https://dev.languagetool.org/languages
- API HTTP: https://languagetool.org/http-api/swagger-ui/
- Java API e raccomandazione di usare il server HTTP: https://dev.languagetool.org/java-api
