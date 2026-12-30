# TAB — Android companion bridge

**Stato:** CANONICO

**Stato della scheda:** aggiornata al 30 dicembre 2026; evidenza positiva storica del companion, integrazione corrente non attiva né verificata. Il transport Python mantenuto è stato hardenizzato in main, ma non è stato ancora provato sul dispositivo.

## Ruolo e separazione

L'Android companion bridge è un adattatore fixed-purpose separato dal bridge GitHub–Termux. Le operazioni documentate sono `status` e `isolated_probe`; non è un dispatcher di task, non riceve shell o comandi arbitrari e non abilita Goose.

La prova fixed-byte della PR #173 riguarda invece `bridge_smoke_cli.py` eseguito da Termux. Non va usata come prova del trasporto Android companion: sono due percorsi distinti.

## Evidenza storica: round-trip riuscito su Android build #167

Il 10 dicembre 2026, dopo l'installazione dell'APK build #167 prodotto dalla workflow Android della PR [#142](https://github.com/FrancescoCognome/termoose/pull/142), il proprietario ha eseguito l'unico `isolated_probe` read-only autorizzato per quella build.

- Workflow build #167, run ID `48439384047`, sorgente `927da3b5a4329784398b773500c077ca76e4dda6`.
- Il Python CLI ha ricevuto la risposta correlata e restituito `status: ok`, protocollo v1.
- La catena dimostrata per quella build è: Python CLI → Android Activity → Termux RunCommand → isolated service → response writer/file → Python CLI.
- La prova ha dichiarato `execution=not-performed`, `goose=not-invoked`, `network=not-used`. Nessun task è stato inviato o eseguito.

Questa evidenza supera i precedenti timeout del percorso di risposta: non è corretto descrivere l'ultimo esito come un timeout o dichiarare il probe non riconciliato. Il protocollo e il client/transport Python sono descritti in [coordination/worker/README.md](../../coordination/worker/README.md); l'esito device-specifico del probe è ricostruito in questa scheda dai riferimenti PR e issue elencati nella sezione Fonti.

## Hardening del transport Python — PR #367

Il transport Python mantenuto (`coordination/worker/android_bridge_transport.py`) avvia ora il launcher `am` in una sessione POSIX dedicata. In caso di timeout, output oltre il limite o altra interruzione, termina il process group dedicato con `SIGKILL`, evitando che un discendente che eredita stdout mantenga aperta la pipe o sopravviva al launcher. Il fallback resta limitato al kill del processo diretto se il group kill non è disponibile.

- PR #367, squash merge `9442b52aea41f25c8d08db6553b8da41241bbe87`.
- Exact-head CI #3894 / run `52732685695`: PASSED, 1052 test TAB; il test specifico del discendente è stato eseguito.
- Post-merge CI #3895 / run `52732986227`: PASSED.

Questa è una verifica Linux/offline del codice Python, non una prova Android/Termux. Non dimostra che il companion sperimentale della PR #142 sia disponibile o installato, e non modifica il suo stato dormiente. Nessun comando arbitrario, task payload, polling o Goose è stato introdotto.

## Limiti di applicabilità attuale

La build positiva apparteneva alla linea sperimentale della PR #142, successivamente abbandonata e chiusa senza merge secondo [issue #200](https://github.com/FrancescoCognome/termoose/issues/200). Il progetto Android `integrations/android/isolated-agent` non è presente nella tree mantenuta di `main`; il client/transport Python è invece presente come componente dormiente.

Di conseguenza:

- è dimostrato un round-trip storico metadata-only su quella specifica build;
- non è dimostrata l'attuale disponibilità del companion da un checkout pulito, né la sua installazione o attivazione corrente;
- non è dimostrata la riproducibilità con una build mantenuta;
- il risultato non è una prova di sandbox o di isolamento OS del processo Termux.

## Limiti di sicurezza

- Nessun task payload, dispatch generale o workspace operation è dimostrato.
- Nessuna invocazione o esecuzione Goose è autorizzata.
- Il probe fixed-purpose non dimostra controllo generale dell'egress né isolamento tra processi con lo stesso UID.
- Una prova Android companion riuscita non equivale al round-trip GitHub → Termux → GitHub.

## Fonti

- [PR #142](https://github.com/FrancescoCognome/termoose/pull/142) — build Android sperimentale #167.
- [PR #146](https://github.com/FrancescoCognome/termoose/pull/146) — correzione del trasporto/response writer.
- [Issue #145](https://github.com/FrancescoCognome/termoose/issues/145) — tracciamento del probe.
- [Issue #200](https://github.com/FrancescoCognome/termoose/issues/200) — chiusura della linea Android sperimentale.
- [Snapshot completo di integration readiness alla baseline F5(a)](https://github.com/FrancescoCognome/termoose/blob/2c200f59e4a2f94d0f0d4b36b7954523a676f9ff/docs/TAB_INTEGRATION_READINESS.md) — provenienza storica del probe e della build #167.

Una nuova prova richiede una build mantenuta, una catena di provenienza verificabile e un'autorizzazione one-shot separata. Nessun retry, deployment o task execution è autorizzato da questa scheda.
