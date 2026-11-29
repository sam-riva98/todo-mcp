import pytest
from starlette.testclient import TestClient

from todo_mcp import DASHBOARD_PORT, _dashboard_app

BASE = f"http://localhost:{DASHBOARD_PORT}"
JSON = {"Content-Type": "application/json"}


@pytest.fixture
def client():
    return TestClient(_dashboard_app(), base_url=BASE)


def crea(client, **campi):
    r = client.post("/api/task", json={"titolo": "a", "categoria": "X", **campi})
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- uso normale

def test_pagina_e_lista(client):
    assert "<title>Todo</title>" in client.get("/").text
    crea(client, titolo="primo")
    dati = client.get("/api/task").json()
    assert [t["titolo"] for t in dati["task"]] == ["primo"]
    assert dati["categorie"][0]["categoria"] == "X"


def test_crea_modifica_elimina(client):
    t = crea(client, priorita="alta", scadenza="2026-12-04")
    assert t["origine"] == "dashboard"
    r = client.patch(f"/api/task/{t['id']}", json={"stato": "chiuso", "nota_chiusura": "ok", "id": "ignorato"})
    assert r.status_code == 200
    assert (r.json()["stato"], r.json()["nota_chiusura"]) == ("chiuso", "ok")
    assert client.delete(f"/api/task/{t['id']}").status_code == 200
    assert client.get("/api/task").json()["task"] == []


def test_accetta_origin_della_dashboard_e_127(client):
    r = client.post("/api/task", json={"titolo": "a", "categoria": "X"}, headers={"Origin": BASE})
    assert r.status_code == 201
    altro = TestClient(_dashboard_app(), base_url=f"http://127.0.0.1:{DASHBOARD_PORT}")
    assert altro.get("/api/task", headers={"Origin": f"http://127.0.0.1:{DASHBOARD_PORT}"}).status_code == 200


# ---------------------------------------------------------------- errori: 400/404, mai 500

@pytest.mark.parametrize("corpo", ["{non è json", "[1, 2]", '"testo"', "", "\xff"])
def test_corpo_non_valido(client, corpo):
    r = client.post("/api/task", content=corpo.encode("latin-1"), headers=JSON)
    assert r.status_code == 400
    assert r.json()["errore"]


@pytest.mark.parametrize("campo, valore", [("titolo", 5), ("categoria", ["X"]), ("priorita", {"a": 1}),
                                           ("scadenza", 20261204), ("riferimento", True)])
def test_campi_non_testuali(client, campo, valore):
    r = client.post("/api/task", json={"titolo": "a", "categoria": "X", campo: valore})
    assert r.status_code == 400
    assert campo in r.json()["errore"]
    t = crea(client)
    r = client.patch(f"/api/task/{t['id']}", json={campo: valore})
    assert r.status_code == 400


def test_valori_non_validi(client):
    assert client.post("/api/task", json={"titolo": " ", "categoria": "X"}).status_code == 400
    assert client.post("/api/task", json={"titolo": "a", "categoria": "X", "priorita": "boh"}).status_code == 400
    t = crea(client)
    assert client.patch(f"/api/task/{t['id']}", json={"stato": "boh"}).status_code == 400
    assert client.patch(f"/api/task/{t['id']}", content=b"{", headers=JSON).status_code == 400


def test_task_inesistente(client):
    assert client.patch("/api/task/99", json={"titolo": "x"}).status_code == 404
    assert client.delete("/api/task/99").status_code == 404


# ---------------------------------------------------------------- richieste da altri siti

def test_post_text_plain_rifiutata(client):
    # la richiesta "semplice" che un altro sito può mandare senza preflight
    corpo = b'{"titolo": "iniettato", "categoria": "X"}'
    r = client.post("/api/task", content=corpo, headers={"Content-Type": "text/plain", "Origin": "https://evil.example"})
    assert r.status_code == 403
    r = client.post("/api/task", content=corpo, headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    r = client.patch("/api/task/1", content=corpo, headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415
    assert client.get("/api/task").json()["task"] == []


@pytest.mark.parametrize("origin", ["https://evil.example", "null", f"http://localhost:{DASHBOARD_PORT + 1}",
                                    f"https://localhost:{DASHBOARD_PORT}"])
def test_origin_estranea_rifiutata(client, origin):
    t = crea(client)
    h = {"Origin": origin}
    assert client.get("/api/task", headers=h).status_code == 403
    assert client.post("/api/task", json={"titolo": "x", "categoria": "X"}, headers=h).status_code == 403
    assert client.patch(f"/api/task/{t['id']}", json={"titolo": "x"}, headers=h).status_code == 403
    assert client.delete(f"/api/task/{t['id']}", headers=h).status_code == 403
    assert client.get("/api/task").json()["task"][0]["titolo"] == "a"


@pytest.mark.parametrize("host", ["evil.example", f"evil.example:{DASHBOARD_PORT}", "localhost", "localhost:1"])
def test_host_estraneo_rifiutato(host):
    # DNS rebinding: il nome dell'attaccante punta a 127.0.0.1, ma il browser manda il suo Host
    client = TestClient(_dashboard_app(), base_url=f"http://{host}")
    assert client.get("/").status_code == 403
    assert client.get("/api/task").status_code == 403
    assert client.post("/api/task", json={"titolo": "x", "categoria": "X"}).status_code == 403
