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

La PR draft [#174](https://github.com/FrancescoCognome/termoose/pull/174) aggiunge copertura mock/offline per `main()` e publisher e hardening del ciclo manuale. La CI sulla head `6bbd90b2cf000354deab72fb00ed8eac43b4a3b3` ([run #2682](https://github.com/FrancescoCognome/termoose/actions/runs/50099522143)) è SUCCESS: 111 test router e 480 test TAB. La PR è aperta, non integrata e senza review formale registrata.

La revisione aggiornata distingue i punti risolti da quelli ancora aperti:

1. **Verifica post-pubblicazione — corretta nella PR #174:** il risultato della verifica successiva al POST viene controllato; se la PR perde `tab:ready`, il comando non restituisce successo. La correzione non è ancora presente in `main` finché #174 resta non integrata.
2. **Preflight publisher — migliorato, non conclusivo:** entrambi i token vengono letti e validati prima della worktree e dello smoke. Il controllo verifica file, ownership, permessi e formato, ma non dimostra che il PAT abbia `issues:write`. Un token formalmente valido ma privo del permesso può quindi far fallire la receipt dopo lo smoke; il marker persistente blocca il retry automatico e richiede riconciliazione manuale.
3. **Durata del read token in memoria — corretta nella head più recente di #174:** dopo l'ultimo uso del client read, il codice imposta `read_publisher.token = None` prima di preparare la worktree e avviare lo smoke. Un test verifica che il riferimento sia già rilasciato quando inizia l'esecuzione. La correzione resta nella PR draft e non è ancora presente in `main`; la CI sulla head `56224170e56dff0878ee6dd16a03fce251c557e2` ([run #50124073378](https://github.com/FrancescoCognome/termoose/actions/runs/50124073378)) è SUCCESS: 111 test router e 480 test TAB.
4. **Concorrenza locale — coperta, con limiti:** la PR #174 aggiunge lock esclusivo e marker persistente per PR/base/head. Il lock coordina processi che condividono lo stesso HOME; il marker sopravvive a errori e crash e blocca retry automatici. Entrambi richiedono riconciliazione manuale in caso di esito incerto.
5. **Concorrenza cross-device — non risolta:** il controllo remoto receipt (`GET` commenti seguito da `POST`) non è atomico. Due dispositivi potrebbero superare contemporaneamente il controllo e avviare lo smoke. Non invocare la stessa revisione PR da dispositivi diversi; questa implementazione non garantisce exactly-once distribuito.

Questi limiti non autorizzano ad ampliare il perimetro del comando. La CI resta mock/offline e non sostituisce la verifica Termux.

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