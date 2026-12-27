# Workflow di sviluppo

**Stato:** CANONICO

Questa guida definisce il ciclo di modifica del monorepo. Non introduce ancora un framework applicativo né una toolchain unica.

## 1. Classificare il materiale

Prima di intervenire, classificare ogni sorgente come:

- **proprietaria mantenuta**: codice scritto per Termoose e destinato a evolvere qui;
- **adapter/integration**: codice Termoose che dialoga con un progetto o servizio esterno;
- **dipendenza upstream**: codice mantenuto nel repository originale;
- **snapshot recuperato**: copia storica conservata per provenienza e confronto;
- **artefatto runtime**: configurazione, log o file specifico del dispositivo, non necessariamente versionabile.

La classificazione deve essere visibile nel percorso e nel README del componente. Uno snapshot non diventa sorgente attiva solo perché è l'unico file disponibile.

## 2. Ciclo di modifica

1. **Baseline** — annotare branch, commit, file coinvolti e stato noto.
2. **Progettazione** — descrivere responsabilità, input/output, dipendenze e modalità di errore.
3. **Implementazione** — mantenere la modifica circoscritta al componente.
4. **Test** — unit test deterministici, poi test d'integrazione con dipendenze simulate.
5. **Revisione** — controllare sicurezza, compatibilità, logging, configurazione e rollback.
6. **Documentazione** — aggiornare README del componente, decisioni e manifest se necessario.
7. **Rilascio** — solo dopo i gate previsti; il merge non equivale al deployment su Termux.

## 3. Confini tra componenti

- Le applicazioni in `apps/` possiedono entrypoint e ciclo di vita.
- I contratti condivisi sono versionati e indipendenti dal linguaggio in `packages/contracts/`.
- Le librerie Python e Node.js restano separate; non creare wrapper comuni senza almeno due consumatori reali.
- `integrations/` contiene adapter Termoose verso Goose, TermSearch e Android; non fork completi.
- `config/` contiene esempi e default non segreti. Le impostazioni del dispositivo restano esterne.
- `deploy/` contiene procedure di rilascio, non una seconda copia dei sorgenti.
- `archive/` è storico e non viene importato in produzione per default.

## 4. Contratti e versionamento

Prima di collegare due componenti con lifecycle o runtime distinti, definire:
- identificatore e versione del contratto;
- schema degli input e degli output;
- errori strutturati e timeout;
- regole di compatibilità e campi opzionali;
- comportamento in caso di provider/servizio non disponibile;
- esempi validi, invalidi e test automatici.

Preferire JSON Schema per payload JSON interoperabili. Non fissare prematuramente un protocollo RPC o un event bus: scegliere in base ai confini reali e ai requisiti misurati.

## 5. Configurazione e segreti

Separare quattro livelli:
1. default sicuri versionati;
2. esempi documentati e privi di credenziali;
3. override locali per ambiente/dispositivo, esclusi da Git;
4. segreti forniti tramite environment o file protetti locali.

Un valore segreto non deve comparire in fixture, output CI, eccezioni o log. Le API key non sono necessarie per i test simulati.

## 6. Test strategy

| Livello | Scopo | Dipendenze |
|---|---|---|
| Statico | Sintassi, formati, manifest, link, schema | Nessun servizio runtime |
| Unit | Funzioni e regole isolate | Fixture sintetiche |
| Contract | Compatibilità tra implementazioni e schema | Mock/local process |
| Integration | Confini tra componenti | Servizi simulati o locali |
| Device smoke | Compatibilità Android/Termux reale | Dispositivo e autorizzazione esplicita |
| Live provider | Verifica con API esterne | Credenziali e consenso separati |

CI esegue i livelli che non richiedono device o segreti. Device smoke e live provider sono gate separati e non devono essere simulati come se fossero già passati.

## 7. Branch e pull request

- Una branch per tranche coerente.
- PR contro `main`, con descrizione di obiettivo, non-obiettivi, rischio e verifica.
- Non mischiare migrazioni di codice con aggiornamenti massivi di formattazione.
- Non forzare push su branch condivisi.
- Una PR è pronta al merge solo quando i controlli richiesti sono verdi e i file modificati sono stati revisionati.

## 8. Provenienza delle migrazioni

Per ogni codice recuperato indicare origine, data, commit/hash disponibile, modifiche applicate, test effettuati e lacune. Conservare lo snapshot originario; la versione migrata deve avere una propria storia e test. Non dichiarare equivalenza runtime senza una verifica sul dispositivo.
