# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/); versioni [SemVer](https://semver.org/lang/it/).

## [Unreleased]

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

[Unreleased]: https://github.com/sam-riva98/todo-mcp/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/sam-riva98/todo-mcp/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/sam-riva98/todo-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/sam-riva98/todo-mcp/releases/tag/v0.1.0
