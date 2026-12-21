# TAB — auditor read-only

**Stato della scheda:** corrente al 17 dicembre 2026.

## Ruolo

L'auditor read-only è un componente trusted separato dal codice della PR sottoposta a verifica. Acquisisce una fotografia bounded del repository e produce un report strutturato. Non è un dispatcher, non esegue il codice della PR e non apre i gate di esecuzione.

## Bundle R3.5.4

- Versione: `2026.12.14-r3.5.4`.
- Manifest: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-14-r3.5.4.json`.
- Source commit: `d094b8abb1d50a9a4992a8163b064770124da88d`.
- Worker tree: `0311cacc186d886c3dc36b63880d523c410b8b0e`.
- Allowlist: 9 moduli Python, 152.485 byte.
- `static_checks.py` è l'unico blob runtime diverso rispetto a R3.5.3; lo scanner mantiene pattern noti ed euristiche ad alta entropia.

## Installazione e preflight Termux

Secondo l'evidenza registrata il 15 dicembre 2026, R3.5.4 è stato installato esplicitamente in una directory privata versionata. L'inventario indipendente ha verificato 9/9 file, 152.485 byte, nessun file extra e nessun symlink.

- Doctor `audit-only`: `passed`, 9/9 controlli.
- Self-test `audit-only`: `passed`, 5/5 controlli.
- Il dry-run del planner era non scrivente: nessuna mutazione del repository e nessun uso della rete.
- L'installazione non ha attivato polling, persistenza report, publisher, Goose o task execution.

L'entrypoint corretto è il modulo Python dichiarato dal manifest, non l'avvio diretto del file con import relativi.

## M1 — audit one-shot e pubblicazione del report

Il proprietario ha confermato che M1 è stata eseguita manualmente su Termux con il bundle R3.5.4 e che il report è stato pubblicato sulla PR [#167](https://github.com/FrancescoCognome/termoose/pull/167#issuecomment-7789675093).

- PR auditata: #167, head `eb16a9aa…`, base `e4c8ce4d…`.
- Esito del report: `findings`, con 8 controlli passati, 1 fallito e 3 finding.
- I tre finding `high-entropy-token` sono stati sottoposti a spot-check indipendente: i valori erano configurazione di modello, placeholder `KEY=local` e riferimenti documentali, non credenziali.
- La classificazione dei tre finding come falsi positivi è quindi supportata dallo spot-check; l'audit resta comunque `findings`, non `clean`.
- La label `tab:ready` è stata rimossa dopo la pubblicazione. La PR #167 è stata poi chiusa senza merge.

La prova dimostra un ciclo manuale read-only audit → report redatto su GitHub per quella PR. Non dimostra l'esecuzione del codice della PR, né autorizza audit automatici ricorrenti.

## CI e limiti di provenienza

La CI pubblica della PR [#1](https://github.com/FrancescoCognome/termoose-public/pull/1) ha verificato una selezione curata della linea R3.5.3. Non certifica automaticamente il bundle privato R3.5.4, il repository privato completo, Termux o l'isolamento OS.

La CI privata sulla baseline consolidata e sulla PR #174 è una verifica distinta. Non sostituisce le prove locali su Termux.

## Lavoro residuo

1. Correggere i falsi positivi dello scanner in una revisione separata, con nuova versione e nuovi pin del bundle.
2. Aggiungere regressioni che mantengano il rilevamento dei segreti reali; non abbassare soglie o introdurre esclusioni ampie senza prove positive/negative.
3. Mantenere separati audit stdout-only e persistenza report R5; la persistenza non va dichiarata disponibile su Termux senza la verifica della primitiva richiesta.
4. Non ripetere M1 come se fosse ancora da eseguire: è una prova completata e documentata.
5. Qualunque nuovo audit su checkout reale richiede una scelta esplicita del checkout e autorizzazione separata; nessun polling o audit automatico è attivo.