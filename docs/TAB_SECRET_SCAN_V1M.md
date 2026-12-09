# TAB V1-M — secret scanner locale bounded e redacted

**Stato:** la registry V1-J ora include il check obbligatorio `secret-scan`. Scansiona soltanto file added/modified del diff workspace; non conserva né stampa i valori rilevati.

## Regole

Pattern ad alta confidenza per:
- header di private key PEM/OpenSSH;
- AWS access key e assegnazioni AWS secret key;
- GitHub PAT/token;
- OpenAI e Anthropic API key;
- npm token;
- Slack token;
- Google API key;
- Stripe live/restricted key;
- Twilio API key;
- JWT;
- assegnazioni generiche di api_key/access_token/client_secret/password/secret.

Aggiunge una euristica di entropia Shannon per candidati alfanumerici/base64-like di almeno 32 caratteri. Ignora placeholder comuni e file binari con NUL. I file sono limitati a 1 MiB ciascuno e 10 MiB complessivi, gli stessi limiti dei parser statici.

## Risultato e privacy

Ogni finding contiene soltanto path relativo, numero di linea e rule ID. Il valore segreto non entra nel report, nello stato o nell'output CLI. Il report contiene solo il conteggio e un riepilogo redatto; la CLI mostra path/line/rule per permettere la correzione.

Qualsiasi finding rende `secret-scan=failed` e l'esito complessivo failed. Il check è obbligatorio nella policy locale per poter eseguire `check`; il task non può rimuoverlo. Se integrity o scope falliscono, secret scan viene skipped.

## Limiti

È un set di regole curato più euristica, **non una garanzia completa di assenza segreti**. Non copre ogni provider, formato, encoding, secret split/obfuscation o file binario. Non sostituisce GitHub secret scanning, Gitleaks/TruffleHog o review umana. Non deve essere usato come unica barriera per pubblicare codice non attendibile.

## Test

Test sintetici verificano token GitHub e private-key detection, redazione dei valori e ignorare un placeholder. Nessun segreto reale è incluso.
