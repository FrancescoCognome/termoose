# TAB Read-Only Auditor R3.5.4 — preparazione repository (14 dicembre 2026)

## Scopo e perimetro

R3.5.4 è una nuova revisione del bundle trusted read-only, preparata per includere la logica aggiornata del secret scanner della PR privata #154. È una tranche **solo repository**: non installa, non attiva e non esegue il bundle su Termux.

- Manifest: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-14-r3.5.4.json`
- Versione: `2026.12.14-r3.5.4`
- Source commit: `d094b8abb1d50a9a4992a8163b064770124da88d`
- Tree `coordination/worker`: `0311cacc186d886c3dc36b63880d523c410b8b0e`
- Allowlist runtime: 9 moduli Python, 152.485 byte.
- Dipendenze runtime: standard library Python e Git; nessun pacchetto pip.

## Allowlist e pin

R3.5.4 mantiene la stessa chiusura runtime di nove moduli di R3.5.3. Otto blob e dimensioni restano invariati; cambia soltanto `coordination/worker/static_checks.py`:

- Blob precedente: `5d6cb4ec9c44e3371e9954a8335339bb29ad3adc`, 26.295 byte.
- Blob R3.5.4: `daa4dd20487fbb2f931d796a3f07b3e98b69d070`, 28.171 byte.

Il totale passa da 150.609 a 152.485 byte. Il tree pin riguarda l'intera directory `coordination/worker`, non soltanto i nove file installati. Nel confronto tra il source commit R3.5.3 e il source commit R3.5.4 risultano sette percorsi modificati sotto `coordination/worker`: README, scanner e cinque moduli del PR verifier. Il nuovo tree è stato costruito a partire dal tree R3.5.3 applicando i blob correnti di tutti e sette i percorsi; i moduli PR verifier restano fuori dall'allowlist runtime.

## Confini di sicurezza mantenuti

Il manifest mantiene i gate R3.5.3:

- doctor e self-test obbligatori, entrambi con profilo `audit-only`;
- persistenza report disabilitata nel preflight;
- dry-run obbligatorio;
- installazione esplicita, in directory versionata, senza sovrascrittura o attivazione automatica;
- nessun fetch di rete durante il dry-run;
- esclusi polling, publisher, PR report publication, Goose, Android bridge, task lifecycle e workspace MCP.

La nuova versione non modifica la directory R3.5.3 già presente su Termux e non autorizza installazione, attivazione, polling, publisher, Goose o esecuzione di codice PR.

## Verifiche disponibili

- I moduli `tests.coordination.test_readonly_auditor` e `tests.coordination.test_static_checks` sono stati eseguiti su Termux sulla HEAD della PR #154 `f2f488707b3648f4f10d90d9bdb77cc2fba3a975`: 51/51 test superati (`Ran 51 tests in 8.218s — OK`).
- Il pin blob di ciascuno dei nove file runtime è stato letto da GitHub; otto corrispondono a R3.5.3 e il nono è il nuovo scanner.
- Il tree pin `0311cacc186d886c3dc36b63880d523c410b8b0e` è quello dichiarato dal manifest aggiornato; il test repository-wide deve confermarlo usando la history Git completa. Il dry-run locale R3.5.4 deve ancora essere ripetuto.
- Nessuna CI privata è stata avviata. La CI pubblica non valida questo bundle privato.

## Gate successivi

1. Eseguire il test `tests.coordination.test_tab_auditor_deploy` sul branch di questa tranche e verificare che il manifest R3.5.4 produca un dry-run esatto, non scrivente e con tutti i pin coerenti.
2. **Implementato nel branch di preparazione:** il PR verifier accetta sia R3.5.3 sia R3.5.4, ma usa R3.5.4 come default; il publisher usa R3.5.4 come versione predefinita nei metadati. Se R3.5.4 non è installato, il preflight deve bloccarsi senza fallback automatico a R3.5.3.
3. Sul pre-fix HEAD `d61b87cb298fb4a35113cbedac222165f082a26b`, la suite Termux dei tre moduli ha prodotto 32/38 test superati, 4 failure e 2 errori. Cinque esiti publisher derivavano dal default discordante R3.5.3/R3.5.4 tra `publish()` e `build_redacted_report_comment()`; l'altro errore era il commit sorgente `d094b8a` assente dal clone shallow. Il default publisher e il test del marker sono ora allineati in questa tranche; il recupero del commit e la ripetizione della suite restano da eseguire.
4. Solo dopo revisione e autorizzazione esplicita, valutare separatamente installazione, doctor/self-test e nuovo audit read-only.

R3.5.4 è preparato ma **non verificato tramite dry-run, non installato e non attivato**. Il default del PR verifier punta già a R3.5.4: finché il bundle non sarà installato, una sua invocazione deve restare bloccata dal preflight trusted.
