# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/); versioni [SemVer](https://semver.org/lang/it/).

## [Unreleased]

### Aggiunto
- Dashboard: il titolo della scheda mostra quante cose ci sono da fare, "(5) Todo", e l'icona prende un
  pallino rosso quando qualcosa è scaduto.
- Test (`pytest`, in `tests/`) per il livello dati e per l'API della dashboard, compresi i controlli
  contro le richieste da altri siti; girano nella CI.

### Corretto
- API della dashboard: un corpo che non è JSON valido, non è un oggetto o contiene campi non testuali
  dava errore 500; ora risponde 400 con il motivo. Modificare un task inesistente dà 404 invece di 400.

## [0.3.0] - 2026-11-29

### Aggiunto
- Dashboard: sezione *Completati negli ultimi 7 giorni* (chiusa di default) da cui riaprire un task;
  il dettaglio di un task chiuso mostra data e nota di chiusura e il tasto "Riapri".
- Dashboard: scorciatoie da tastiera `j`/`k` (e frecce) per muoversi, `x` chiude/riapre, `e` modifica.
- README: istruzioni macOS per la finestra dedicata (`--app`), alias da terminale e `TODO_MCP_SCRIPT`.

### Sicurezza
- La dashboard accetta solo richieste con `Host` locale, `Origin` assente o della dashboard stessa e,
  per le scritture, `Content-Type: application/json`. Prima una pagina di un altro sito aperta nel browser
  poteva creare task con una POST `text/plain` (e leggerli via DNS rebinding), e quei titoli arrivavano
  poi a Claude tramite `lista_task`.

## [0.2.0] - 2026-11-29

### Aggiunto
- Licenza MIT.

### Modificato
- Dashboard ridisegnata come lista delle sole cose da fare, raggruppata per categoria: una riga per
  task con barra rossa/ambra per urgente/alta e scadenza a destra. Il cerchio a sinistra chiude il
  task (con "Annulla"), un click sulla riga apre il dettaglio. I task "in corso" compaiono come da fare;
  quelli chiusi non sono più mostrati.

## [0.1.1] - 2026-10-23

### Corretto
- Avvio su Mac Intel: `cryptography` vincolata sotto la 49 (le versioni successive non hanno
  wheel per x86_64 e la compilazione richiede Xcode e Rust). Vincolo limitato a macOS x86_64.

## [0.1.0] - 2026-10-23

### Aggiunto
- Server MCP (stdio) con i tool `aggiungi_task`, `lista_task`, `lista_categorie`, `chiudi_task`,
  `aggiorna_task`, `riapri_task`, `elimina_task`, `dashboard`.
- Dashboard web su `localhost:8765`, con finestra dedicata (`--app`).
- Plugin `todo-panel` per Claude Code (pannello laterale, comando `/todo`).

[Unreleased]: https://github.com/sam-riva98/todo-mcp/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/sam-riva98/todo-mcp/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/sam-riva98/todo-mcp/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/sam-riva98/todo-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/sam-riva98/todo-mcp/releases/tag/v0.1.0
