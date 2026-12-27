# Renderer Markdown per Goose su Termux — design approvato

**Stato:** [DECISIONE DI DESIGN] — direzione approvata dall'utente; nessuna modifica al binario o ai sorgenti Goose.  
**Data:** 25–26 novembre 2026.  
**Baseline:** Goose 1.6.0 in Termux.

## Requisito utente

L'utente ha scelto:
- rendering in tempo reale durante lo streaming;
- estetica ibrida, tra tipografia terminale e piccoli elementi ASCII/HUD;
- non mostrare i marcatori Markdown grezzi (asterischi, cancelletto, backtick) nell'output di Termux.

Il Markdown originale deve restare intatto nel contenuto della conversazione; cambia soltanto la rappresentazione terminale.

## Comportamento atteso

- Titoli Markdown trasformati in intestazioni terminali compatte.
- Grassetto/corsivo resi come stili ANSI, senza delimitatori.
- Liste e citazioni impaginate con rientri leggibili.
- Tabelle adattate alla larghezza effettiva del terminale, con fallback per schermi stretti.
- Blocchi di codice preservati, con rientro e syntax highlighting quando disponibile.
- Rendering incrementale di stream frammentati senza esporre markup grezzo o rompere le tool call.
- Gestione robusta di Markdown incompleto durante lo streaming e fallback testuale sicuro.

## Estetica e componenti

- Estetica ibrida, sobria e leggibile, con priorità alla densità informativa.
- Figlet e font Gangshit possono essere usati per banner opzionali; non devono essere il motore del rendering.
- L'utente ha rilevato che i caratteri Figlet sono troppo grandi per l'uso ordinario su Termux.
- I temi Markdown Goose esistenti (ad es. light/dark/ansi) evidenziano il markup ma non equivalgono a un renderer che rimuove i delimitatori.

## Vincoli e prerequisiti

- La versione installata riportata è Goose 1.6.0, binario precompilato.
- Nell'audit della conversazione `rustc` e `cargo` erano presenti tramite rustup ma senza toolchain predefinita; non era quindi pronto un ambiente di compilazione verificato.
- Prima di modificare Goose occorre recuperare i sorgenti esatti della versione 1.6.0, verificare renderer e streaming, preparare una toolchain isolata e un backup del binario.
- Non modificare o sostituire l'installazione corrente durante la fase di audit.

## Piano di lavoro

1. Recuperare e fissare il sorgente Goose 1.6.0 e la licenza.
2. Individuare il renderer Markdown e il flusso TUI/streaming.
3. Definire un parser incrementale con gestione di chunk, code fence e markup incompleto.
4. Preparare test golden per titoli, liste, tabelle, citazioni, link, codice, Unicode e terminali stretti.
5. Misurare overhead e time-to-first-token.
6. Implementare su fork/branch separato.
7. Confrontare output e comportamento tool con il binario originale.
8. Distribuire soltanto dopo test e procedura di rollback.

**Non-obiettivi:** cambiare il contenuto Markdown salvato, introdurre un motore ASCII art pesante, modificare il protocollo dei tool o alterare le approvazioni di Goose.

Nessun sorgente Goose è stato copiato, nessuna build è stata eseguita e nessun file sul dispositivo è stato modificato nella conversazione esportata.
