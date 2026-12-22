# Agenda, calendario Android e Mindwtr

**Stato:** CANONICO

## Componenti storici

- `agenda.py` in `~/kai-ecosystem/scripts/agenda.py`, alias storico `~/.local/bin/agenda`.
- Configurazione storica `~/kai-ecosystem/agenda.json`.
- Backend calendario Android predefinito: `adb`.
- Mindwtr: snapshot `data.json` sincronizzato via WebDAV/Nextcloud, letto e scritto tramite `rclone`.

Percorsi e configurazioni devono essere verificati prima dell'uso.

## Calendario Android

Memoria del 21–22 novembre:
- Calendario locale ID 1 indicato come scrivibile.
- Calendari ID 37 e 38 inclusi nell'insieme dei calendari occupati.
- ID 30–35 relativi a calendari astronomici; ID 36 festività, sola lettura.
- Timezone `Europe/Rome`.
- Orari di lavoro configurati 08:00–21:00.
- Slot minimo 30 minuti.

Identità e permessi vanno verificati nuovamente prima di scrivere.

## Mindwtr / Nextcloud

- Il remote rclone `nextcloud` risultava configurato; la radice corrispondeva alla cartella di sync Mindwtr.
- `data.json` risultava leggibile e non cifrato nella prova del 19 novembre.
- Merge documentato: per ID, vince la revisione `rev` più alta, poi `updatedAt`; entità presenti da un solo lato restano.
- Creazione: UUID nuovo, `rev=1`.
- Modifica: incremento `rev`, `revBy="termux-agent"`.
- Backup locale prima di ogni scrittura in `~/kai-ecosystem/backups/mindwtr`.
- Verifica dopo la scrittura.
- Nessuna cancellazione automatica.

## Test riportati

- `agenda.py` v2 ha letto e scritto task/progetti.
- Task creati sono comparsi nell'app dopo sincronizzazione manuale.
- Una task completata di prova non compariva nelle liste standard, probabilmente perché filtrata.
- La lettura degli eventi reali del calendario è riuscita.
- Un flusso Goose/GPT-OSS -> MiniCPM ha creato una task e un evento e ne ha verificato la rilettura.

## Problemi aperti

- `rish` via Shevery non funzionava nella prova: timeout e `RISH_APPLICATION_ID`; preferenza per rish, con adb come fallback.
- `agenda free` aveva restituito un falso stato "tutto libero": richiede test di regressione.
- ADB poteva apparire temporaneamente offline.
- Estrazione eventi con AILO e pianificazione intelligente nelle fasce libere restavano da completare.
- Dati di prova da verificare e ripulire manualmente, senza cancellazioni automatiche.

## Revisione del codice storico

La revisione statica di agenda-v2.py è in AGENDA_REVIEW.md. Lo snapshot non è approvato per la promozione finché non vengono risolti concorrenza, restore, verifica post-write, timezone e shell quoting.

## Regole di integrità

Non cancellare task o eventi automaticamente. Fare backup, scrivere una sola entità per volta durante i test, rileggere il dato e verificare la sincronizzazione dall'app.