# TAB — bridge GitHub–Termux

**Stato della scheda:** corrente al 18 dicembre 2026.  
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

La PR draft [#181](https://github.com/FrancescoCognome/termoose/pull/181) è la candidata di consolidamento di #174 + #179: integra lock esclusivo e marker persistente, preflight dei due token, rilascio del riferimento read PAT prima dello smoke, receipt verificata e cleanup post-receipt di `tab:ready`. La head corrente `c67454b7f0f55148d83bd586bbd2cfc8027ee862` ha superato la CI Linux/offline ([run #50357114127](https://github.com/FrancescoCognome/termoose/actions/runs/50357114127)): router 111/111 e suite TAB 510/510. La head include l'allowlist locale del publisher, la riconciliazione condivisa smoke/report e il read-back esatto delle receipt dopo POST riusciti o ambigui. GLM ha revisionato la precedente head `a67ad8c74e`, segnalando F1–F5; tutte le osservazioni sono state corrette e coperte da test sulla head corrente. Codex ha revisionato la head corrente senza rilevare problemi maggiori; la security review separata resta in attesa. Il finding P2 sulla DELETE ambigua del publisher report è stato corretto sulla head corrente. #181 resta draft, aperta e non integrata; #174 e #179 restano PR sorgente e non vanno unite separatamente.

La revisione del consolidamento distingue i punti verificati dai limiti residui:

1. **Preflight publisher — migliorato, non conclusivo:** entrambi i token vengono letti e validati prima della worktree e dello smoke. Il controllo verifica file, ownership, permessi e formato, ma non dimostra che il PAT abbia `issues:write`. Un token formalmente valido ma privo del permesso può quindi far fallire la receipt dopo lo smoke; il marker persistente blocca il retry automatico e richiede riconciliazione manuale. La prova dei permessi effettivi richiede una successiva operazione live autorizzata.
2. **Durata del read token in memoria:** il codice azzera `read_publisher.token` prima della worktree; dopo il fetch azzera anche `manager.fetch_token`, `client.token` e il riferimento locale al read token prima di leggere/eseguire i byte approvati. Il publisher PAT non è inserito nell'ambiente del processo figlio.
3. **Lock e marker locali:** un lock esclusivo serializza processi che condividono lo stesso HOME; un marker persistente per PR/base/head impedisce retry automatici dopo errori o crash. Ogni creazione di directory è seguita dal fsync del parent; marker e directory finale sono sincronizzati prima dell'esecuzione. La riconciliazione del marker resta manuale; il meccanismo non coordina dispositivi diversi.
4. **Receipt e cleanup:** il cleanup `tab:ready` avviene soltanto dopo il read-back positivo della receipt. Un errore di cleanup resta distinto e non invalida la receipt. Se i riferimenti cambiano prima della DELETE, non viene mutata la label. Anche se la DELETE o la verifica post-DELETE restituisce un errore ambiguo, il publisher rilegge la PR: considera rimossa la label soltanto se assente sulla stessa revisione; se è cambiato soltanto l'head, riaccoda solo dopo aver verificato la stessa PR open/draft, repository, base e ref. Anche l'esito ambiguo del POST di riaccodamento viene verificato con un ulteriore read-back.
5. **Race residua:** la sequenza GET→POST di riaccodamento non è atomica; una mutazione concorrente dopo la lettura di eleggibilità resta possibile. Non esiste garanzia exactly-once distribuita. Non invocare la stessa revisione da dispositivi diversi.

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
- completare la review della PR consolidata #181 e verificare head/CI effettive;
- verificare i permessi effettivi del publisher PAT con prova live separata e autorizzata; mantenere esplicita la race GET→POST e il limite cross-device;
- mantenere i byte eseguiti vincolati a un pin approvato e la receipt legata agli SHA;
- mantenere separati audit, test/build, manutenzione, esecuzione e pubblicazione;
- non abilitare polling o dispatch prima dei gate OS-isolation/egress e dell'autorizzazione esplicita.