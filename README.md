# todo-mcp

Lista personale delle attività, condivisa tra **Claude Desktop**, **Claude Code** e una **dashboard web**.

- `todo_mcp.py` — server MCP (stdio) + dashboard web in background
- `dashboard.html` — pagina della dashboard
- Dati: SQLite in `~/.todo-mcp/todo.db` (su Windows `%USERPROFILE%\.todo-mcp\todo.db`), unico per tutti i client
- Runtime: [uv](https://docs.astral.sh/uv/); le dipendenze (`mcp<2`, `starlette`, `uvicorn`) sono dichiarate
  in testa allo script e uv crea l'ambiente da solo al primo avvio

## Uso dalle chat

| Cosa dici | Tool |
|---|---|
| "Metti a piano per il progetto X: scrivere i test, priorità alta, entro venerdì" | `aggiungi_task` |
| "Cosa ho da fare?" / "Task aperti su X" / "Solo gli urgenti" | `lista_task` |
| "Quali categorie ho?" | `lista_categorie` |
| "Chiudi il task 12" / "Ho finito i test di X" | `chiudi_task` |
| "Il 7 passalo a urgente, scadenza venerdì" / "Metti in corso il 3" | `aggiorna_task` |
| "Riapri il 12" | `riapri_task` |
| "Elimina il 5" (chiede conferma) | `elimina_task` |
| "Apri la dashboard" | `dashboard` |

Priorità: `urgente`, `alta`, `media` (default), `bassa`. Stati: `aperto`, `in_corso`, `chiuso`.
La categoria è libero testo (progetto o ambito): il server riusa la grafia di una categoria già
esistente ("todo-mcp" → "Todo-MCP") per evitare doppioni. In Claude Code, se non la indichi, Claude
la deduce dal progetto su cui stai lavorando.

## Dashboard

<http://localhost:8765> — attiva finché è aperto almeno un client Claude con il server `todo`
(la prima istanza prende la porta, le altre subentrano entro pochi secondi se questa si chiude).
Lista delle sole cose da fare (i task "in corso" compresi), raggruppata per categoria; la barra a sinistra
segnala urgente (rossa) e alta (ambra). Il cerchio chiude il task, un click sulla riga apre il dettaglio
(modifica, chiusura, eliminazione). Filtri per categoria / priorità / testo, inserimento rapido.
In fondo, *Completati negli ultimi 7 giorni* elenca i task chiusi di recente, con "Riapri".
Si aggiorna da sola ogni 10 s.

Tastiera: `j`/`k` (o le frecce, quando una riga ha il fuoco) per muoversi tra le righe, `x` chiude o riapre
il task selezionato, `e` lo modifica, `Invio` apre il dettaglio, `n` nuova attività, `/` cerca.

Il server accetta solo richieste rivolte a `localhost`/`127.0.0.1` sulla sua porta, con `Origin` assente
o uguale alla dashboard, e scritture in JSON: le pagine di altri siti aperte nel browser non possono né
leggere né creare task (che poi Claude leggerebbe con `lista_task`).

### Finestra "Todo"

Il collegamento **Todo** (menu Start e desktop, scorciatoia **Ctrl+Alt+T**) apre la dashboard in una
finestra dedicata (Edge in modalità app) e, se il server non è attivo, lo avvia in background senza
console. Da chat, "apri la dashboard" (tool `dashboard`) apre la stessa finestra.
Per tenerla sempre a portata: clic destro sull'icona nella barra delle applicazioni → *Aggiungi alla barra*.

Il collegamento esegue:

```powershell
uvw run --script %USERPROFILE%\progetti\todo-mcp\todo_mcp.py --app
```

Solo il server della dashboard, in primo piano (per debug): `uv run --script ... --dashboard`.

## Registrazione

Claude Code (scope utente, vale in tutti i progetti):

```powershell
claude mcp add --scope user todo -- uv run --script %USERPROFILE%\progetti\todo-mcp\todo_mcp.py
```

Claude Desktop, in `%APPDATA%\Claude\claude_desktop_config.json` sotto `mcpServers` (poi riavviare Desktop;
meglio il percorso assoluto di `uv.exe`, che si ottiene con `(Get-Command uv).Source`):

```json
"todo": {
  "command": "C:\\percorso\\di\\uv.exe",
  "args": ["run", "--script", "C:\\Users\\<utente>\\progetti\\todo-mcp\\todo_mcp.py"]
}
```

Variabili d'ambiente opzionali: `TODO_DB` (percorso DB), `TODO_DASHBOARD_PORT` (default 8765),
`TODO_DASHBOARD=0` (non avviare la dashboard).

## Backup

Basta copiare `~/.todo-mcp/todo.db` (`%USERPROFILE%\.todo-mcp\todo.db` su Windows) con Claude chiuso,
o includendo i file `-wal`/`-shm`.

## Pannello in Claude Code

`claude-code-panel/` è un plugin di Claude Code che mostra i task aperti in un pannello accanto alla chat
(comando `/todo`; nel pannello: ○ chiude un task, `a` progetto/tutti, `r` aggiorna, `d` apre la dashboard).
Si apre da solo quando il nome della cartella di lavoro corrisponde a una categoria con task aperti.

È installato a livello utente da un marketplace locale che punta alla cartella stessa:

```powershell
claude plugin marketplace add %USERPROFILE%\progetti\todo-mcp\claude-code-panel
claude plugin install todo-panel@todo-local --scope user
```

Dopo una modifica ai file del pannello basta `/reload-plugins` in una sessione aperta (se il plugin è
installato dal marketplace locale, prima `claude plugin update todo-panel@todo-local`: l'installazione è una copia).
Il tasto `d` avvia `uvw` (Windows) o `uv` (macOS) su `~/progetti/todo-mcp/todo_mcp.py`; se lo script sta altrove,
impostare la variabile d'ambiente `TODO_MCP_SCRIPT` con il suo percorso.

## macOS

Tutto funziona anche su Mac; manca solo il collegamento "Todo" con Ctrl+Alt+T, che è di Windows.

```bash
brew install uv   # oppure: curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/sam-riva98/todo-mcp.git ~/progetti/todo-mcp
claude mcp add --scope user todo -- uv run --script ~/progetti/todo-mcp/todo_mcp.py
claude plugin marketplace add ~/progetti/todo-mcp/claude-code-panel
claude plugin install todo-panel@todo-local --scope user
```

Claude Desktop: in `~/Library/Application Support/Claude/claude_desktop_config.json`, con il percorso
assoluto di `uv` (da `which uv`, di solito `/opt/homebrew/bin/uv`):

```json
"todo": {
  "command": "/opt/homebrew/bin/uv",
  "args": ["run", "--script", "/Users/<utente>/progetti/todo-mcp/todo_mcp.py"]
}
```

Il database sta in `~/.todo-mcp/todo.db`.

**Finestra dedicata.** Come su Windows, `--app` apre la dashboard in una finestra di Chrome (o Edge) in
modalità app, altrimenti in una scheda del browser predefinito; se il server non è attivo lo avvia e resta
in esecuzione a servirlo. Da chat basta dire "apri la dashboard". Per averla a portata da terminale, in `~/.zshrc`:

```bash
alias todo='(uv run -q --script ~/progetti/todo-mcp/todo_mcp.py --app >/dev/null 2>&1 &)'
```

**Repo in un'altra cartella.** Gli esempi usano `~/progetti/todo-mcp`. Se il clone sta altrove, adatta i
percorsi qui sopra e indica al pannello dove trovare lo script, in `~/.claude/settings.json`:

```json
"env": { "TODO_MCP_SCRIPT": "/Users/<utente>/percorso/todo-mcp/todo_mcp.py" }
```

## Sviluppo

- `main` è sempre funzionante: è la versione che usano Claude Desktop e Claude Code.
  Le modifiche piccole vanno direttamente su `main`; quelle lunghe o rischiose su un branch
  (`feat/...`, `fix/...`) da unire con una PR, così la CI gira prima del merge.
- La CI (GitHub Actions) controlla il codice con ruff, la sintassi, i JSON del plugin e lancia i test.
  In locale (ogni test usa un database temporaneo, mai `~/.todo-mcp/todo.db`):

  ```bash
  uv run --python 3.11 --no-project --with-requirements todo_mcp.py --with pytest --with httpx pytest -q tests
  ```
- Ogni modifica rilevante va in `CHANGELOG.md` sotto *Unreleased*.
- Release: sposta le voci sotto una nuova versione nel changelog, aggiorna `version` in
  `claude-code-panel/.claude-plugin/plugin.json` se il pannello è cambiato, poi

  ```bash
  git tag -a vX.Y.Z -m "vX.Y.Z" && git push --follow-tags
  gh release create vX.Y.Z --notes-from-tag
  ```
- Bug e idee: Issues del repo (o, ovviamente, `aggiungi_task` con categoria "todo-mcp").
