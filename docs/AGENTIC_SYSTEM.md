# Goose, strumenti ed esecuzione agentica

## Stato storico

Goose 1.6.0 risultava installato in Termux il 22 novembre 2026. La configurazione standard usava Groq con openai/gpt-oss-120b; il router locale era configurato separatamente tramite XDG_CONFIG_HOME=~/goose-xdg/goose. Nessuno di questi dettagli è una verifica runtime attuale.

Goose è il componente che esegue materialmente i comandi attraverso le estensioni/tool configurati. Il modello pianifica e decide; Goose esegue e riporta l'esito.

## Flusso storico testato

- GPT-OSS-120B riceveva la richiesta principale e coordinava.
- Le richieste principali con strumenti venivano inoltrate al router e al provider cloud.
- Il router riduceva strumenti e prompt per il coordinatore.
- I subtask agentici venivano eseguiti da MiniCPM5-2B.
- MiniCPM aveva accesso a developer__shell e developer__text_editor nel profilo descritto.
- execution_mode=sequential era stato testato.
- I risultati venivano verificati con letture successive o conteggi shell.
- Per i task agenda e matematica, il router poteva restringere il worker al solo developer__shell se d1 superava la soglia prevista.

## Wrapper citati

kai, kai.sh, goose-auto.sh, goose-local.sh, goose-hybrid.sh, goose-delegate.sh. Quest'ultimo risultava non funzionante su Goose 1.6.0 nella fotografia storica. I nomi e i percorsi vanno verificati prima dell'uso.

Arresto manuale storico: pkill -f scripts/router.py; pkill -f llama-server; termux-wake-unlock. Non eseguire alla cieca: prima verificare processi, PID e script correnti.

## Sicurezza

La guardia storica bloccava alcune famiglie di comandi distruttivi nelle risposte non in streaming dei backend locali. La cronologia riporta una conferma utente entro 10 minuti dal blocco, che autorizzava un solo comando per 120 secondi.

Limiti documentati:
- risposte in streaming non coperte;
- una lista di pattern non è una sandbox completa;
- il modello non deve decidere se un'azione è sicura;
- KAI_ALLOW_DANGER=1 disattivava la guardia nella configurazione storica: non usarlo salvo test isolati e consapevoli.

Prima di affidare dati reali, completare copertura streaming, test negativi, audit dei tool e procedure di rollback. Il filtro dei comandi non sostituisce autorizzazioni Android, sandbox, backup o verifica.

## Verifica

Non fidarsi della sola dichiarazione del modello. Usare exit code, file riletti, test automatici, schema/validazione JSON, conteggi indipendenti, verifica post-scrittura, timeout e controllo processi.

## Preferenze operative

Per attività da terminale: un unico blocco pronto da copiare alla volta; attendere l'output prima di proporre il blocco successivo. Preferire script su file a blocchi con righe molto lunghe.
