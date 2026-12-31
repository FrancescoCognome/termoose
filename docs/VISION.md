# Visione e principi

**Stato:** CANONICO

## Obiettivo

Realizzare un ecosistema agentico personale su Android/Termux che combini modelli locali e cloud, Goose, script deterministici, servizi specializzati e una knowledge base evolutiva.

Le tre funzioni di riferimento:
1. **Assistente personale:** agenda, calendario, attività e pianificazione del tempo.
2. **Esecuzione agentica:** codice, shell, automazioni e gestione del telefono tramite interfacce autorizzate.
3. **Conoscenza:** acquisizione, organizzazione, recupero ed evoluzione della memoria del sistema e, in seguito, della conoscenza personale.

Servizi trasversali previsti: routing decisionale, privacy/PII, matematica, traduzione, ricerca web, memoria e supervisione.

## Principi architetturali

### 1. Orchestrazione probabilistica, esecuzione deterministica
I modelli interpretano richieste, pianificano, scelgono strategie, diagnosticano e supervisionano. Le operazioni ripetibili e verificabili vanno eseguite da script, API o procedure deterministiche.

### 2. d1 come livello decisionale trasversale
d1 può influenzare routing, preset, strategie, retry, escalation, selezione tool e condizioni di stop, nei limiti in cui accuratezza, latenza e risorse lo giustificano. Non è un'autorità assoluta: sicurezza, autorizzazioni, integrità dei dati e vincoli di risorse restano deterministici.

### 3. Routing gerarchico e adattivo
Il sistema sceglie macrocategoria, modello, prompt, lingua, strumenti, collaborazione e strategia di recupero. Le decisioni vanno riviste sulla base di risultati osservabili.

### 4. Efficienza adattiva
Token, contesto, chiamate, RAM e tempo si allocano in funzione del compito e delle risorse. Non si minimizzano i token in assoluto: si ottimizza il costo complessivo per un risultato corretto.

### 5. Knowledge base prioritaria sull'ecosistema
La prima base documenta componenti, script, modelli, configurazioni, dipendenze, log, errori, benchmark, decisioni e procedure. La conoscenza personale è una fase successiva.

### 6. Collaborazione tra modelli
I modelli possono collaborare in parallelo o in sequenza, criticarsi e passarsi risultati strutturati. Council e fork si attivano quando il beneficio atteso giustifica il costo.

### 7. Lingua scelta in base al task
L'italiano è la lingua dell'interazione con l'utente, non necessariamente quella ottimale per ogni passaggio interno. La politica linguistica si basa su benchmark e costo di traduzione.

### 8. Soluzioni ricorrenti formalizzate
Un problema risolto più volte diventa, quando opportuno, script, test, regola, procedura o pagina di knowledge base.

## Vincoli

- Android è un ambiente a risorse limitate e può terminare processi in background.
- Un solo modello pesante alla volta è il vincolo operativo riportato; va rimisurato.
- I modelli grandi sono destinati soprattutto a elaborazioni differite/offline.
- Goose è l'agente che esegue materialmente i comandi; non è un modello.
- Le azioni pericolose richiedono controlli deterministici e autorizzazioni esplicite.

## Confine di progetto

Segretar IA (precedentemente Termoose) è l'ecosistema agentico personale per Android/Termux. Kai è stato discusso come assistente/interfaccia separata e possibile integrazione futura, ma **non è implementato né va considerato parte del runtime corrente**.

## Direzione strategica evolutiva — 31 dicembre 2026

La visione comprende ora requisiti più ampi per Second Brain e qualità epistemica, coordinamento globale, delega tramite summon, Council dinamico, autonomia graduata, verifica anti-allucinazioni trasversale, evoluzione continua con regressioni persistenti, funzionamento offline-first, forecasting e portafoglio di opportunità. La sintesi concordata, con distinzioni fra decisioni, requisiti e questioni aperte, è in [STRATEGIC_GRILLING_SYNTHESIS_2026-12-31.md](STRATEGIC_GRILLING_SYNTHESIS_2026-12-31.md). I requisiti non implicano implementazione o attivazione.
