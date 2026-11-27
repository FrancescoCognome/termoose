# Revisione statica di agenda-v2.py

**Oggetto:** archive/recovered-2026-11-22/agenda-v2.py  
**Hash registrato per lo snapshot archiviato:** 36676b33e89f45ff38fd6bec70e133b40451cbb8  
**Metodo:** lettura statica del file; nessun comando eseguito, nessun accesso a Termux/Nextcloud/calendario.  
**Provenienza:** il contenuto è stato confrontato il 27-11 con il blocco di codice v2 in Kai + Goose - Parte 2.md (L5824); corrispondenza esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale. Questa verifica riguarda lo snapshot archiviato, non la cattura runtime del 26-11.  
**Esito:** snapshot utile per ricostruire il comportamento, ma non approvato per promozione operativa senza correzioni e test.

## Funzioni presenti

- Lettura calendario Android via Content Provider, usando ADB o rish.
- Ricerca eventi e calcolo fasce libere.
- Creazione eventi con controllo delle sovrapposizioni e opzione --force.
- Lettura snapshot Mindwtr tramite rclone.
- Elenco, ricerca, creazione, completamento e aggiornamento task.
- Backup locale prima delle mutazioni Mindwtr.
- Upload snapshot su Nextcloud e rilettura dopo la scrittura.
- Ripristino da backup locale.

## Problemi da correggere prima della promozione

### Critici

1. **Concorrenza e perdita di aggiornamenti.** mutate() legge lo snapshot, modifica una copia e carica l'intero data.json senza lock né controllo che il file remoto non sia cambiato nel frattempo. Una modifica concorrente da Mindwtr o da un'altra istanza può essere sovrascritta.
2. **Restore senza verifica post-scrittura.** cmd_restore() valida il JSON e crea un backup dello stato corrente, ma dopo l'upload non rilegge lo snapshot né verifica che il ripristino sia riuscito.
3. **Verifica debole della mutazione.** verified() controlla soltanto che la revisione riletta sia >= alla revisione attesa. Una revisione successiva ma con contenuto diverso può essere interpretata come successo. Verificare anche campi modificati, revBy e identità dell'entità.

### Alti

4. **Timezone non coerente.** cmd_add() interpreta la data con datetime.strptime() come ora locale del sistema, poi scrive eventTimezone dalla configurazione Europe/Rome. Se timezone sistema e configurazione differiscono, l'evento può essere spostato. Definire un unico modello timezone-aware.
5. **Eventi all-day convertiti in UTC.** cmd_cal() usa fromtimestamp(..., timezone.utc) solo per eventi all-day, mentre gli eventi normali usano il timezone locale. Può mostrare il giorno sbagliato vicino al confine UTC.
6. **Shell string costruite.** android() passa una stringa a adb shell o rish -c. Il titolo sostituisce l'apostrofo con uno spazio, ma calendar_id e timezone provengono dalla configurazione e sono interpolati senza validazione. Validare e quotare ogni valore; preferire argomenti strutturati dove possibile.
7. **Creazione evento senza read-after-write.** cmd_add() stampa "Evento creato" dopo content insert, ma non interroga il Content Provider per verificare evento, orario, calendario e ID effettivamente scritti.
8. **Upload non transazionale.** mutate() usa un file temporaneo fisso _upload.json, non usa un lock, non lo elimina e non verifica hash/versione remota prima dell'upload.
9. **Configurazione corrotta silenziata.** cfg() ignora qualsiasi errore di lettura JSON e prosegue con i default; ciò può cambiare backend, calendari e remote senza avvisare.

### Medi / da chiarire

10. I backup hanno timestamp con precisione al secondo: due mutazioni nello stesso secondo possono collidere.
11. cmd_restore() accetta un percorso arbitrario leggibile dall'utente; il ripristino dovrebbe essere limitato a backup verificati nella directory prevista o richiedere conferma esplicita.
12. read_snapshot() non impone un limite dimensionale al file scaricato.
13. parse_rows() interpreta l'output testuale di content query; valori contenenti virgole o delimitatori possono rendere il parsing fragile.
14. Il campo startTime dei task riceve parse_date(), che produce una data senza ora. Verificare lo schema Mindwtr prima di scrivere quel campo.
15. busy_calendars e write_calendar usano ID numerici storici; non considerarli stabili tra dispositivi o reinstallazioni.
16. La funzione backup() elimina i backup più vecchi oltre gli ultimi 30: confermare che la retention sia desiderata e che il backup sia stato completato prima della pulizia.

## Salvaguardie già presenti

- Backup dello snapshot raw prima delle mutazioni task.
- Verifica che il backup di restore sia JSON leggibile.
- Ricerca task ambigua rifiutata, con richiesta di ID.
- Controllo duplicato titolo in creazione, con --force esplicito.
- Validazione di status e priority.
- Incremento rev, revBy e updatedAt sulle modifiche.
- Rilettura del data.json dopo le normali mutazioni.
- Controllo sovrapposizione prima di creare eventi, salvo --force.

## Piano di test offline/sintetico

1. Fixture JSON Mindwtr con task, progetti, campi opzionali, cancellazioni logiche e revisioni.
2. Test mutazioni senza rete usando un mock rclone; simulare modifica concorrente tra read e upload.
3. Test di verifica con revisione maggiore ma contenuto non corrispondente.
4. Test di restore con file valido, corrotto, esterno alla directory e upload fallito.
5. Test timezone con Europe/Rome, UTC, cambio ora legale e eventi all-day.
6. Test Content Provider con output sintetico, titoli con virgole, apostrofi, Unicode e valori null.
7. Test shell injection su titolo, timezone, calendar_id e remote path.
8. Test idempotenza, backup collision, pulizia temporanei e retention.

## Decisione

Conservare agenda-v2.py come **snapshot storico**. Prima di promuoverlo, correggere almeno i punti 1–9, creare fixture e test automatizzati, poi fare un confronto non distruttivo con lo schema effettivo di Mindwtr. L'audit live del dispositivo resta separato e non è stato eseguito.
