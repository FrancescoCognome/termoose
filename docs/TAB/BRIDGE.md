# TAB — bridge GitHub–Termux

**Stato della scheda:** corrente al 17 dicembre 2026.  
**Baseline GitHub verificata:** `main` @ `5253d54e89f94676f5a09c75c7450254cd121b00`.

## Obiettivo architetturale

Il bridge deve trasformare una PR GitHub in una richiesta dichiarativa, non in un comando remoto. Termux deve verificare repository, PR, base/head SHA, integrità del contenuto e policy locale; un dispatcher trusted deve associare un operation ID a un entrypoint locale e a parametri tipizzati. L'esecuzione e la pubblicazione devono essere capability separate.

Nessun input GitHub può fornire shell, argv, script inline o percorsi arbitrari. Il risultato deve riferirsi al commit esatto e avere output limitato e redatto.

## Capacità effettivamente implementata

La PR [#172](https://github.com/FrancescoCognome/termoose/pull/172) ha aggiunto a `main` un comando manuale per un solo smoke approvato:

1. L'operatore seleziona esplicitamente repository, numero PR e head SHA.
2. L'intake accetta una sola PR draft `tab:ready` con base `main`, presente in una coda non troncata e senza ambiguità.
3. Il worktree recupera il commit esatto.
4. Il comando legge soltanto `tests/bridge_smoke/smoke.py` da quel commit.
5. Il Git blob SHA deve essere esattamente `f42fc4630badf6df64906644c733737524ac0e88`; ogni altro contenuto viene rifiutato.
6. I byte approvati sono eseguiti via Python `-I -S -`, con nonce casuale, directory temporanea, ambiente figlio minimo senza credenziali, timeout di 5 secondi e output esatto limitato a 256 byte.
7. Il publisher produce una receipt redatta, legata a PR, base SHA e head SHA.

Questa è una capability fissa e manuale. Non è un dispatcher generale e non autorizza l'esecuzione del resto della PR.

## Evidenza di esecuzione su Termux

La PR di prova [#173](https://github.com/FrancescoCognome/termoose/pull/173) conteneva il solo file smoke con il blob approvato ed è stata chiusa senza merge. Il proprietario ha riferito l'esecuzione manuale su Termux con `status=passed`; la receipt GitHub riporta lo stesso nonce e il risultato Android ([commento #7803402564](https://github.com/FrancescoCognome/termoose/pull/173#issuecomment-7803402564)).

**Conclusione limitata:** è dimostrato il percorso PR selezionata → telefono → esecuzione dei byte fissi approvati → receipt GitHub. Non è dimostrata l'esecuzione sicura di codice arbitrario proveniente da una PR, né la capacità di eseguire test/build generici.

## Test e correzioni ancora in review

La PR draft [#174](https://github.com/FrancescoCognome/termoose/pull/174) aggiunge copertura mock/offline per `main()` e publisher. La CI sulla head `8d460ccaf059b43329ef31e466aa09ff216a636d` è SUCCESS: 111 test router e 477 test TAB. La PR è aperta, non integrata e senza review formale registrata.

La review del diff ha evidenziato tre punti da tenere distinti:

1. **Verifica post-pubblicazione:** in `main` il valore booleano restituito dalla seconda `_verify_current_pr()` non viene controllato. La PR #174 aggiunge il controllo e il test per il caso in cui la PR perda `tab:ready` dopo il POST. Finché #174 non è integrata, la correzione non va descritta come presente in `main`.
2. **Token publisher caricato dopo lo smoke:** il comando legge il publisher token soltanto dopo l'esecuzione dei byte approvati. Se il file/token manca, lo smoke può essere già stato eseguito ma non può essere pubblicata la receipt. Il processo figlio non riceve credenziali; resta da valutare una soluzione che verifichi in anticipo la disponibilità del publisher senza esporre il token al processo eseguito.
3. **Credenziale read in memoria:** dopo il preflight, il codice azzera `token`, `client.token` e `manager.fetch_token`, ma l'oggetto `read_publisher` creato con lo stesso read PAT resta in scope fino al termine del comando. Il token non viene passato al processo figlio; è comunque opportuno azzerare anche quel riferimento dopo l'ultimo uso.
4. **Idempotenza non atomica:** il controllo di una receipt esistente e il successivo POST sono due operazioni separate. Due invocazioni simultanee potrebbero superare entrambe il controllo iniziale. I test presenti coprono la receipt già esistente, non una gara concorrente; non si deve quindi promettere idempotenza atomica.

Questi punti non autorizzano ad ampliare il perimetro del comando. Richiedono una review e, se necessario, una modifica separata con test mirati.

## Limiti attuali

- Il publisher restituisce commenti/receipt redatti; non esegue upload generale di file o artefatti.
- Non è attivo polling persistente, webhook, timer o dispatch automatico.
- I profili generali repo-validation/router/TAB test restano bloccati dal kill switch locale OS/egress.
- I test CI sono mock/offline su runner Linux e non dimostrano compatibilità Termux o sicurezza runtime.
- Il codice PR arbitrario non viene eseguito dal comando approved smoke.
- La prova #173 non apre alcun gate generale.

## Prossimi criteri di accettazione

Prima di ampliare il comando:
- chiudere la review #174 e verificare la head/CI effettive;
- risolvere o accettare esplicitamente i limiti di token publisher e concorrenza;
- mantenere i byte eseguiti vincolati a un pin approvato e la receipt legata agli SHA;
- mantenere separati audit, test/build, manutenzione, esecuzione e pubblicazione;
- non abilitare polling o dispatch prima dei gate OS-isolation/egress e dell'autorizzazione esplicita.