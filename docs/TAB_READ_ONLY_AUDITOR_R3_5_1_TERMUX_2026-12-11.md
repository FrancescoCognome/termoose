# TAB Read-Only Auditor R3.5.1 — riconciliazione bundle Termux

**Data:** 11 dicembre 2026  
**PR:** #148 — branch `feat/tab-readonly-auditor-roadmap-20261210`  
**Ambito:** verifica e installazione inattiva; nessuna attivazione, audit reale o uso dei report persistenti.

## Esito

La prima installazione etichettata R3.5 su Termux è valida rispetto al manifest effettivamente usato durante l'installazione, ma quel manifest era una revisione precedente del bundle. Il successivo controllo del manifest corrente sul branch PR ha rilevato una revisione più recente con gli stessi identificatori di release R3.5 ma pin differenti. Per evitare di sovrascrivere o confondere artefatti, il bundle corretto è stato pubblicato come **R3.5.1**.

## Confronto dei pin

| Campo | Bundle installato su Termux | Bundle corrente riconciliato |
|---|---|---|
| Versione manifest | 2026.12.11-r3.5 | 2026.12.11-r3.5.1 |
| Source commit | `fe087ca1e1f3c2bfc77c45db78a2fd5921e42ea0` | `21624cc8e4eb9c5b5f360943da97e8d394fc1c14` |
| Worker tree SHA-1 | `280fc25ffb0889cbf384aefa970664f9d99f1bb4` | `7c790bfa4c97ca9656bfc8a73a9b85d3ed9d9388` |
| Moduli | 28 | 28 |
| Byte runtime | 390.480 | 392.110 |
| `audit_report_store.py` | 15.369 byte | 16.999 byte |

Il controllo Git sul dispositivo ha confermato che il tree del commit `21624cc8...` è `7c790bfa...`. Il manifest corrente del branch PR pinna esattamente questo commit/tree e include i blob SHA-1 per tutti i moduli. La differenza runtime rilevante è nel modulo di persistenza dei report; non è corretto considerare la prima installazione come verifica della revisione aggiornata.

## Evidenze dispositivo della prima installazione

L'utente ha riportato:
- installazione in `~/.local/opt/termoose-auditor/2026.12.11-r3.5`;
- 28 file / 390.480 byte, directory 0700 e file 0600;
- source commit `fe087ca1...`, tree `280fc25f...`;
- `--doctor`: passed (Python 3.14, Git 2.56.1 e primitive filesystem/process-group);
- `--self-test`: passed (synthetic Git init, sintassi Python/JSON, secret scan, ripetibilità read-only, HEAD/index/source invariati; fixture rimossa).

Questi risultati sono validi per il bundle precedente effettivamente installato. Non dimostrano il comportamento del bundle corrente R3.5.1.

## Correzione repository

- Aggiunto `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-11-r3.5.1.json`, con versione distinta e pin source/tree/blob del bundle corrente.
- Aggiunta la manifest R3.5.1 alla regressione `test_checked_in_bundle_manifests_match_their_pinned_source_trees`.
- La verifica CI deve superare il dry-run del nuovo manifest prima di una nuova prova dispositivo.

## Stato e confini

- R3.5 precedente resta installato nella sua directory; non è stato sovrascritto né rimosso.
- R3.5.1 è preparato nel repository, non installato sul dispositivo.
- Nessuna attivazione, nessun audit reale, nessun `--persist-report` su HOME reale, nessuna modifica a configurazioni o checkout.
- Goose non invocato; task non acquisiti né eseguiti; bridge e router non utilizzati.
- L'installazione R3.5.1 richiede una nuova autorizzazione esplicita e userà una directory versionata distinta: `~/.local/opt/termoose-auditor/2026.12.11-r3.5.1`.
