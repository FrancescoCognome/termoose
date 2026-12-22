# Disegno del deployment Termux

**Stato: design generale non implementato; pilot TAB Read-Only Auditor implementato nel repository e validato in CI.** R3.5.4 è stato installato e verificato su Termux nel profilo audit-only; il pilot non attiva componenti né modifica configurazioni generali. Ogni nuova prova sul telefono richiede autorizzazione esplicita.

## Obiettivi

- Rendere il deployment ripetibile e separato dallo sviluppo.
- Conservare configurazioni locali, credenziali e dati personali fuori dal repository.
- Consentire preflight, backup, verifica post-deploy e rollback.
- Supportare componenti Python e Node.js senza forzarli in un unico runtime.
- Evitare che un aggiornamento del repository interrompa servizi già funzionanti.

## Modello di rilascio proposto

1. **Checkout** — recuperare una revisione Git esplicita, non un branch mobile non fissato.
2. **Preflight** — controllare spazio, versioni runtime, dipendenze, porte richieste, processi e directory locali.
3. **Stage** — preparare la nuova revisione in una directory distinta dalla versione attiva.
4. **Configure** — collegare gli override locali e verificare schema/permessi senza copiarli nel repository.
5. **Validate** — eseguire controlli statici e test del componente prima di attivarlo.
6. **Activate** — cambiare la revisione attiva con un'operazione reversibile, preservando la precedente.
7. **Health check** — verificare processi, endpoint e una prova funzionale non distruttiva.
8. **Commit release** — registrare commit, configurazione non segreta, risultati e timestamp.
9. **Rollback** — ripristinare la revisione precedente e verificare nuovamente lo stato.

Il meccanismo concreto di attivazione (directory versionate, link simbolico o altro) sarà scelto dopo un test di compatibilità Termux e dopo aver verificato i percorsi effettivamente usati dagli script. Non assumere che un cambio di symlink sia sufficiente per processi già avviati.

## Layout runtime candidato

```text
$PREFIX/var/lib/termoose/       # stato e dati gestiti dal progetto
$PREFIX/var/log/termoose/      # log operativi
$HOME/.config/termoose/        # configurazioni locali e segreti
$HOME/termoose/releases/       # checkout/revisioni preparate
$HOME/termoose/current         # riferimento alla revisione attiva (da validare)
```

Questo layout è indicativo: non è stato verificato sul dispositivo e non deve essere creato senza audit dei percorsi attuali. I dati Mindwtr, calendario, modelli GGUF e altri dati personali restano nelle loro posizioni dedicate; non vanno copiati dentro una release.

## Dipendenze e riproducibilità

- Ogni componente dichiara runtime e dipendenze proprie.
- Le versioni installate devono essere confrontate con quelle supportate.
- Python: usare un lock/requirements per il componente quando la migrazione sarà pronta.
- Node.js: mantenere package manifest e lockfile del componente.
- Non scaricare modelli o binari durante un deploy ordinario, salvo esplicita fase separata e verifica di hash.
- Non aggiornare automaticamente llama.cpp, Goose, modelli o progetti upstream come effetto collaterale del deploy Termoose.

## Sicurezza

- Le credenziali sono fornite localmente e non incluse nei pacchetti di release.
- I log non devono contenere API key, header di autorizzazione o dati personali non necessari.
- Le operazioni distruttive richiedono un preflight esplicito e un percorso di recupero.
- Il deployment non deve cambiare permessi globali o eseguire cleanup ricorsivi non circoscritti.

## Criteri per passare all'implementazione

Prima di scrivere gli script:
1. completare l'inventario delle sorgenti attive e dei percorsi Termux;
2. migrare un componente pilota con test di regressione;
3. verificare su Termux il layout, i permessi, i processi e il meccanismo di attivazione;
4. dimostrare backup e rollback su una copia di prova;
5. documentare le differenze tra installazione iniziale e aggiornamento.

## Fuori ambito

Questa fase non installa software, non modifica il router o l'agenda, non aggiorna TermSearch, non tocca i modelli e non configura API key.
