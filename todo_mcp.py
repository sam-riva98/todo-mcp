# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=1.20,<2", "starlette", "uvicorn"]
#
# [tool.uv]
# # cryptography >= 49 non ha più wheel per i Mac Intel (e compilarla richiede Xcode e Rust)
# constraint-dependencies = ["cryptography<49; sys_platform == 'darwin' and platform_machine == 'x86_64'"]
# ///
"""Todo MCP: lista di attività condivisa tra Claude Desktop, Claude Code e una dashboard web locale.

Avvio:
    uv run --script todo_mcp.py              server MCP (stdio) + dashboard in background se la porta è libera
    uv run --script todo_mcp.py --dashboard  solo dashboard web (http://localhost:8765)
    uvw run --script todo_mcp.py --app       apre la dashboard in una finestra dedicata (avvia il server se serve;
                                             uvw su Windows non apre console, su macOS si usa uv)

Variabili d'ambiente:
    TODO_DB              percorso del database SQLite (default: ~/.todo-mcp/todo.db)
    TODO_DASHBOARD_PORT  porta della dashboard (default: 8765)
    TODO_DASHBOARD       "0" per non avviare la dashboard insieme al server MCP
"""

import os
import socket
import sqlite3
import sys
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

DB_PATH = Path(os.environ.get("TODO_DB") or Path.home() / ".todo-mcp" / "todo.db")
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_PORT = int(os.environ.get("TODO_DASHBOARD_PORT", "8765"))
DASHBOARD_URL = f"http://localhost:{DASHBOARD_PORT}"
DASHBOARD_RIPROVA = 3  # secondi tra un tentativo e l'altro di prendere la porta quando è occupata

PRIORITA = {"urgente": 1, "alta": 2, "media": 3, "bassa": 4}
PRIORITA_NOME = {v: k for k, v in PRIORITA.items()}
STATI = ("aperto", "in_corso", "chiuso")
CAMPI_MODIFICABILI = ("titolo", "descrizione", "categoria", "priorita", "stato", "scadenza", "riferimento")


# --------------------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS task (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    titolo        TEXT    NOT NULL,
    descrizione   TEXT    NOT NULL DEFAULT '',
    categoria     TEXT    NOT NULL DEFAULT 'Generale',
    priorita      INTEGER NOT NULL DEFAULT 3,
    stato         TEXT    NOT NULL DEFAULT 'aperto',
    scadenza      TEXT,
    riferimento   TEXT    NOT NULL DEFAULT '',
    origine       TEXT    NOT NULL DEFAULT '',
    creato_il     TEXT    NOT NULL,
    aggiornato_il TEXT    NOT NULL,
    chiuso_il     TEXT,
    nota_chiusura TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_task_stato ON task (stato, categoria);
"""


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _db() as conn:
        # WAL: più processi (Desktop, Code, dashboard) leggono e scrivono senza bloccarsi
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)


def _ora():
    return datetime.now().isoformat(timespec="seconds")


def _dict(riga):
    d = dict(riga)
    d["priorita"] = PRIORITA_NOME.get(d["priorita"], "media")
    return d


def _priorita(valore):
    v = (valore or "media").strip().lower()
    if v not in PRIORITA:
        raise ValueError(f"Priorità non valida: {valore!r}. Valori ammessi: {', '.join(PRIORITA)}")
    return PRIORITA[v]


def _stato(valore):
    v = (valore or "").strip().lower().replace(" ", "_")
    if v not in STATI:
        raise ValueError(f"Stato non valido: {valore!r}. Valori ammessi: {', '.join(STATI)}")
    return v


def _scadenza(valore):
    if not valore or not str(valore).strip():
        return None
    try:
        return date.fromisoformat(str(valore).strip()).isoformat()
    except ValueError:
        raise ValueError(f"Scadenza non valida: {valore!r}. Usa il formato AAAA-MM-GG")


def _categoria(conn, valore):
    """Riusa la grafia di una categoria già esistente (confronto case-insensitive) per non creare doppioni."""
    nome = " ".join((valore or "").split()) or "Generale"
    riga = conn.execute(
        "SELECT categoria FROM task WHERE categoria = ? COLLATE NOCASE ORDER BY id LIMIT 1", (nome,)
    ).fetchone()
    return riga[0] if riga else nome


class TaskInesistente(ValueError):
    pass


def leggi_task(task_id):
    with _db() as conn:
        riga = conn.execute("SELECT * FROM task WHERE id = ?", (task_id,)).fetchone()
    if not riga:
        raise TaskInesistente(f"Task #{task_id} inesistente")
    return _dict(riga)


def crea_task(titolo, categoria, priorita="media", descrizione="", scadenza=None, riferimento="", origine=""):
    titolo = (titolo or "").strip()
    if not titolo:
        raise ValueError("Il titolo è obbligatorio")
    ora = _ora()
    with _db() as conn:
        cur = conn.execute(
            "INSERT INTO task (titolo, descrizione, categoria, priorita, scadenza, riferimento, origine,"
            " creato_il, aggiornato_il) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (titolo, (descrizione or "").strip(), _categoria(conn, categoria), _priorita(priorita),
             _scadenza(scadenza), (riferimento or "").strip(), origine, ora, ora),
        )
        task_id = cur.lastrowid
    return leggi_task(task_id)


def modifica_task(task_id, nota_chiusura=None, **campi):
    attuale = leggi_task(task_id)
    valori = {}
    with _db() as conn:
        for campo, valore in campi.items():
            if campo not in CAMPI_MODIFICABILI or valore is None:
                continue
            if campo == "titolo":
                valore = valore.strip()
                if not valore:
                    raise ValueError("Il titolo non può essere vuoto")
            elif campo == "categoria":
                valore = _categoria(conn, valore)
            elif campo == "priorita":
                valore = _priorita(valore)
            elif campo == "stato":
                valore = _stato(valore)
            elif campo == "scadenza":
                valore = _scadenza(valore)
            else:
                valore = valore.strip()
            valori[campo] = valore

        if "stato" in valori and valori["stato"] != attuale["stato"]:
            if valori["stato"] == "chiuso":
                valori["chiuso_il"] = _ora()
                valori["nota_chiusura"] = (nota_chiusura or "").strip()
            elif attuale["stato"] == "chiuso":
                valori["chiuso_il"] = None
                valori["nota_chiusura"] = ""
        if not valori:
            return attuale

        valori["aggiornato_il"] = _ora()
        assegnazioni = ", ".join(f"{c} = ?" for c in valori)
        conn.execute(f"UPDATE task SET {assegnazioni} WHERE id = ?", (*valori.values(), task_id))
    return leggi_task(task_id)


def cancella_task(task_id):
    task = leggi_task(task_id)
    with _db() as conn:
        conn.execute("DELETE FROM task WHERE id = ?", (task_id,))
    return task


def elenco_task(categoria=None, stato="aperti", priorita=None, testo=None):
    """stato: 'aperti' (aperto + in_corso), 'chiusi', 'tutti' o uno stato specifico."""
    where, parametri = [], []
    stato = (stato or "aperti").strip().lower()
    if stato == "aperti":
        where.append("stato <> 'chiuso'")
    elif stato == "chiusi":
        where.append("stato = 'chiuso'")
    elif stato != "tutti":
        where.append("stato = ?")
        parametri.append(_stato(stato))
    if categoria:
        where.append("categoria = ? COLLATE NOCASE")
        parametri.append(categoria.strip())
    if priorita:
        where.append("priorita = ?")
        parametri.append(_priorita(priorita))
    if testo:
        where.append("(titolo LIKE ? OR descrizione LIKE ? OR riferimento LIKE ?)")
        parametri += [f"%{testo.strip()}%"] * 3
    sql = "SELECT * FROM task"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY categoria COLLATE NOCASE, stato = 'chiuso', priorita, scadenza IS NULL, scadenza, id"
    with _db() as conn:
        return [_dict(r) for r in conn.execute(sql, parametri)]


def elenco_categorie():
    with _db() as conn:
        righe = conn.execute(
            "SELECT categoria,"
            " SUM(stato <> 'chiuso') AS aperti,"
            " SUM(stato <> 'chiuso' AND priorita <= 2) AS urgenti_alti,"
            " SUM(stato = 'chiuso') AS chiusi"
            " FROM task GROUP BY categoria ORDER BY aperti DESC, categoria COLLATE NOCASE"
        ).fetchall()
    return [dict(r) for r in righe]


# --------------------------------------------------------------------------- server MCP

from mcp.server.fastmcp import Context, FastMCP  # noqa: E402

mcp = FastMCP(
    "todo",
    instructions=(
        "Lista personale delle attività (TODO) dell'utente, condivisa tra Claude Desktop, Claude Code e una "
        f"dashboard web ({DASHBOARD_URL}). Rispondi in italiano.\n"
        "- Quando l'utente chiede di 'mettere a piano', 'segnare', 'ricordarsi di' o 'aggiungere ai todo' "
        "un'attività, usa aggiungi_task.\n"
        "- Categoria: di norma il progetto su cui verte l'attività oppure un ambito ('Personale', 'Casa', "
        "'Studio'). Prima di inventarne una nuova chiama lista_categorie e "
        "riusa quella esistente più adatta. In Claude Code, se l'utente non la indica, deducila dal progetto "
        "su cui si sta lavorando e dillo nella risposta.\n"
        "- Priorità: urgente, alta, media (default), bassa. Se l'utente non la indica usa 'media'.\n"
        "- Se l'attività cita un ticket, una issue o un link, mettilo in 'riferimento'.\n"
        "- Per chiudere un task serve l'id: se l'utente lo descrive a parole, cercalo con lista_task(testo=...) "
        "e, se ci sono più candidati, chiedi quale.\n"
        "- Non eliminare task (elimina_task) senza conferma esplicita: per le attività completate usa chiudi_task."
    ),
)


def _origine(ctx):
    try:
        return ctx.session.client_params.clientInfo.name
    except Exception:
        return "mcp"


def _riga(t):
    parti = [f"#{t['id']} [{t['priorita']}] {t['titolo']}"]
    meta = []
    if t["stato"] == "in_corso":
        meta.append("in corso")
    if t["stato"] == "chiuso":
        meta.append(f"chiuso il {t['chiuso_il'][:10]}")
    if t["scadenza"]:
        scaduto = t["stato"] != "chiuso" and t["scadenza"] < date.today().isoformat()
        meta.append(f"scadenza {t['scadenza']}{' (SCADUTO)' if scaduto else ''}")
    if t["riferimento"]:
        meta.append(f"rif. {t['riferimento']}")
    if meta:
        parti.append(" · ".join(meta))
    testo = " — ".join(parti)
    if t["descrizione"]:
        testo += f"\n    {t['descrizione']}"
    return testo


def _scheda(t):
    return f"{_riga(t)}\n    categoria: {t['categoria']} · stato: {t['stato']}"


@mcp.tool()
def aggiungi_task(
    titolo: str,
    categoria: str,
    ctx: Context,
    priorita: str = "media",
    descrizione: str = "",
    scadenza: str | None = None,
    riferimento: str = "",
) -> str:
    """Aggiunge un'attività alla lista dei TODO.

    Args:
        titolo: descrizione breve e azionabile dell'attività.
        categoria: progetto, cliente o ambito (riusa una categoria esistente se possibile, vedi lista_categorie).
        priorita: urgente | alta | media | bassa.
        descrizione: dettagli facoltativi.
        scadenza: data facoltativa nel formato AAAA-MM-GG.
        riferimento: facoltativo, es. ticket, issue ('#123') o URL.
    """
    t = crea_task(titolo, categoria, priorita, descrizione, scadenza, riferimento, origine=_origine(ctx))
    return f"Task creato:\n{_scheda(t)}"


@mcp.tool()
def lista_task(
    categoria: str | None = None,
    stato: str = "aperti",
    priorita: str | None = None,
    testo: str | None = None,
) -> str:
    """Elenca i task raggruppati per categoria, ordinati per priorità e scadenza.

    Args:
        categoria: filtra per categoria (nome esatto, case-insensitive).
        stato: 'aperti' (default: aperto + in_corso), 'chiusi', 'tutti', oppure aperto | in_corso | chiuso.
        priorita: filtra per priorità (urgente | alta | media | bassa).
        testo: cerca nel titolo, nella descrizione e nel riferimento.
    """
    task = elenco_task(categoria, stato, priorita, testo)
    if not task:
        return "Nessun task trovato con questi filtri."
    righe, corrente = [], None
    for t in task:
        if t["categoria"] != corrente:
            corrente = t["categoria"]
            n = sum(1 for x in task if x["categoria"] == corrente)
            righe.append(f"\n## {corrente} ({n})")
        righe.append("- " + _riga(t).replace("\n", "\n  "))
    return f"{len(task)} task\n" + "\n".join(righe).lstrip("\n")


@mcp.tool()
def lista_categorie() -> str:
    """Elenca le categorie esistenti con il numero di task aperti, urgenti/alti e chiusi."""
    categorie = elenco_categorie()
    if not categorie:
        return "Nessuna categoria: la lista è vuota."
    return "\n".join(
        f"- {c['categoria']}: {c['aperti']} aperti ({c['urgenti_alti']} urgenti/alti), {c['chiusi']} chiusi"
        for c in categorie
    )


@mcp.tool()
def chiudi_task(id: int, nota: str = "") -> str:
    """Chiude (completa) un task.

    Args:
        id: id del task (vedi lista_task).
        nota: nota facoltativa sull'esito.
    """
    t = modifica_task(id, stato="chiuso", nota_chiusura=nota)
    return f"Task chiuso:\n{_scheda(t)}"


@mcp.tool()
def riapri_task(id: int) -> str:
    """Riapre un task chiuso."""
    t = modifica_task(id, stato="aperto")
    return f"Task riaperto:\n{_scheda(t)}"


@mcp.tool()
def aggiorna_task(
    id: int,
    titolo: str | None = None,
    categoria: str | None = None,
    priorita: str | None = None,
    stato: str | None = None,
    descrizione: str | None = None,
    scadenza: str | None = None,
    riferimento: str | None = None,
) -> str:
    """Modifica i campi di un task; quelli non passati restano invariati.

    Args:
        id: id del task.
        stato: aperto | in_corso | chiuso.
        scadenza: AAAA-MM-GG, oppure stringa vuota per toglierla.
        priorita: urgente | alta | media | bassa.
    """
    t = modifica_task(id, titolo=titolo, categoria=categoria, priorita=priorita, stato=stato,
                      descrizione=descrizione, scadenza=scadenza, riferimento=riferimento)
    return f"Task aggiornato:\n{_scheda(t)}"


@mcp.tool()
def elimina_task(id: int) -> str:
    """Elimina definitivamente un task. Da usare solo su richiesta esplicita: per i task completati usa chiudi_task."""
    t = cancella_task(id)
    return f"Task eliminato: #{t['id']} {t['titolo']}"


@mcp.tool()
def dashboard() -> str:
    """Apre la dashboard dei TODO in una finestra dedicata sul PC dell'utente e ne restituisce l'indirizzo."""
    _apri_finestra()
    return f"Dashboard aperta: {DASHBOARD_URL}"


# --------------------------------------------------------------------------- dashboard web

def _dashboard_app():
    from starlette.applications import Starlette
    from starlette.responses import HTMLResponse, JSONResponse
    from starlette.routing import Route

    def errore(e, codice=400):
        return JSONResponse({"errore": str(e)}, status_code=codice)

    host_ammessi = {f"localhost:{DASHBOARD_PORT}", f"127.0.0.1:{DASHBOARD_PORT}"}
    origini_ammesse = {f"http://{h}" for h in host_ammessi}

    def protetta(gestore):
        """Accetta solo richieste della dashboard stessa (o di client locali senza Origin, come il pannello).
        Blocca le pagine di altri siti aperte nel browser: senza questi controlli potrebbero creare task
        con una POST text/plain, o leggerli via DNS rebinding, e quei titoli finirebbero poi davanti a Claude."""
        async def controllata(request):
            if request.headers.get("host") not in host_ammessi:
                return errore("Host non ammesso", 403)
            origine = request.headers.get("origin")
            if origine is not None and origine not in origini_ammesse:
                return errore("Origine non ammessa", 403)
            tipo = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if request.method in ("POST", "PATCH") and tipo != "application/json":
                return errore("Serve Content-Type: application/json", 415)
            return await gestore(request)
        return controllata

    async def pagina(request):
        # riletta a ogni richiesta: una modifica alla pagina si vede senza riavviare il server
        return HTMLResponse(Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8"))

    async def api_lista(request):
        return JSONResponse({"task": elenco_task(stato="tutti"), "categorie": elenco_categorie()})

    async def corpo(request):
        """Il corpo JSON della richiesta: un oggetto con soli valori testuali (o null), altrimenti ValueError."""
        try:
            dati = await request.json()
        except ValueError:
            raise ValueError("JSON non valido")
        if not isinstance(dati, dict):
            raise ValueError("Serve un oggetto JSON")
        for campo, valore in dati.items():
            if valore is not None and not isinstance(valore, str):
                raise ValueError(f"Il campo {campo!r} deve essere un testo")
        return dati

    async def api_crea(request):
        try:
            dati = await corpo(request)
            t = crea_task(dati.get("titolo"), dati.get("categoria"), dati.get("priorita") or "media",
                          dati.get("descrizione", ""), dati.get("scadenza"), dati.get("riferimento", ""),
                          origine="dashboard")
        except ValueError as e:
            return errore(e)
        return JSONResponse(t, status_code=201)

    async def api_modifica(request):
        try:
            dati = await corpo(request)
            t = modifica_task(int(request.path_params["id"]), nota_chiusura=dati.pop("nota_chiusura", None),
                              **{k: v for k, v in dati.items() if k in CAMPI_MODIFICABILI})
        except TaskInesistente as e:
            return errore(e, 404)
        except ValueError as e:
            return errore(e)
        return JSONResponse(t)

    async def api_elimina(request):
        try:
            t = cancella_task(int(request.path_params["id"]))
        except ValueError as e:
            return errore(e, 404)
        return JSONResponse(t)

    return Starlette(routes=[
        Route("/", protetta(pagina)),
        Route("/api/task", protetta(api_lista), methods=["GET"]),
        Route("/api/task", protetta(api_crea), methods=["POST"]),
        Route("/api/task/{id:int}", protetta(api_modifica), methods=["PATCH"]),
        Route("/api/task/{id:int}", protetta(api_elimina), methods=["DELETE"]),
    ])


def _apri_socket():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows: impedisce a un secondo processo di condividere la porta
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        sock.bind((DASHBOARD_HOST, DASHBOARD_PORT))
    except OSError:
        sock.close()
        return None
    return sock


def servi_dashboard(in_background=True):
    """Serve la dashboard. In background (insieme al server MCP) se la porta è occupata da un'altra istanza
    riprova periodicamente, così la dashboard resta disponibile finché almeno un client Claude è aperto."""
    import uvicorn

    while True:
        sock = _apri_socket()
        if sock is None:
            if not in_background:
                raise SystemExit(f"Porta {DASHBOARD_PORT} occupata: la dashboard è probabilmente già attiva su {DASHBOARD_URL}")
            time.sleep(DASHBOARD_RIPROVA)
            continue
        if not in_background:
            print(f"Dashboard su {DASHBOARD_URL}", file=sys.stderr)
        config = uvicorn.Config(_dashboard_app(), log_config=None, access_log=False, log_level="warning")
        try:
            uvicorn.Server(config).run(sockets=[sock])
        except BaseException:
            if not in_background:
                raise
        finally:
            sock.close()
        if not in_background:
            return
        time.sleep(DASHBOARD_RIPROVA)


def _dashboard_attiva():
    try:
        with socket.create_connection((DASHBOARD_HOST, DASHBOARD_PORT), timeout=0.5):
            return True
    except OSError:
        return False


def _apri_finestra():
    """Apre la dashboard in una finestra a sé (Edge o Chrome in modalità app), altrimenti nel browser predefinito."""
    import subprocess
    import webbrowser

    if sys.platform == "darwin":
        browser = [
            cartella / app
            for cartella in (Path("/Applications"), Path.home() / "Applications")
            for app in ("Google Chrome.app/Contents/MacOS/Google Chrome",
                        "Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
        ]
    else:
        browser = [
            Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
        ]
    for exe in browser:
        if exe.is_file():
            subprocess.Popen([str(exe), f"--app={DASHBOARD_URL}", "--window-size=1200,850"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    webbrowser.open(DASHBOARD_URL)


def apri_app():
    """Collegamento "Todo": avvia la dashboard se non è già attiva e la apre in una finestra dedicata.
    Il processo resta in vita (senza finestra) a servire la dashboard."""
    server = None
    if not _dashboard_attiva():
        server = threading.Thread(target=servi_dashboard, name="dashboard")
        server.start()
        for _ in range(100):
            if _dashboard_attiva():
                break
            time.sleep(0.1)
    _apri_finestra()
    if server:
        server.join()


def main():
    init_db()
    if "--dashboard" in sys.argv:
        servi_dashboard(in_background=False)
        return
    if "--app" in sys.argv:
        apri_app()
        return
    if os.environ.get("TODO_DASHBOARD", "1") != "0":
        threading.Thread(target=servi_dashboard, name="dashboard", daemon=True).start()
    mcp.run()


if __name__ == "__main__":
    main()
