# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/); versioni [SemVer](https://semver.org/lang/it/).

## [Unreleased]

### Modificato
- Dashboard ridisegnata come lavagna Kanban (Da fare / In corso / Fatto) con i task su post-it
  colorati per categoria: trascinamento tra le colonne per cambiare stato, dettaglio completo al click.
  La colonna "Fatto" mostra gli ultimi 7 giorni, lo storico completo con "tutti i fatti".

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

[Unreleased]: https://github.com/sam-riva98/todo-mcp/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/sam-riva98/todo-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/sam-riva98/todo-mcp/releases/tag/v0.1.0
