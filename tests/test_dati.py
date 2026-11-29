import pytest

from todo_mcp import (TaskInesistente, cancella_task, crea_task, elenco_categorie, elenco_task, leggi_task,
                      modifica_task)


def test_crea_con_valori_normalizzati():
    t = crea_task("  Scrivere i test  ", "  Todo-MCP ", "ALTA", scadenza="2026-12-04", riferimento=" #12 ")
    assert t["titolo"] == "Scrivere i test"
    assert t["categoria"] == "Todo-MCP"
    assert t["priorita"] == "alta"
    assert t["stato"] == "aperto"
    assert t["scadenza"] == "2026-12-04"
    assert t["riferimento"] == "#12"


def test_crea_rifiuta_valori_non_validi():
    with pytest.raises(ValueError, match="titolo"):
        crea_task("   ", "X")
    with pytest.raises(ValueError, match="Priorità"):
        crea_task("a", "X", "altissima")
    with pytest.raises(ValueError, match="Scadenza"):
        crea_task("a", "X", scadenza="venerdì")


def test_categoria_riusa_la_grafia_esistente():
    crea_task("a", "Todo-MCP")
    assert crea_task("b", "todo-mcp")["categoria"] == "Todo-MCP"
    assert crea_task("c", "")["categoria"] == "Generale"


def test_chiusura_e_riapertura():
    t = crea_task("a", "X")
    chiuso = modifica_task(t["id"], stato="chiuso", nota_chiusura="fatto")
    assert chiuso["stato"] == "chiuso"
    assert chiuso["chiuso_il"]
    assert chiuso["nota_chiusura"] == "fatto"
    riaperto = modifica_task(t["id"], stato="aperto")
    assert riaperto["chiuso_il"] is None
    assert riaperto["nota_chiusura"] == ""


def test_modifica_lascia_invariati_i_campi_non_passati():
    t = crea_task("a", "X", "urgente", descrizione="note")
    m = modifica_task(t["id"], titolo="b", scadenza="")
    assert (m["titolo"], m["priorita"], m["descrizione"], m["scadenza"]) == ("b", "urgente", "note", None)
    with pytest.raises(ValueError, match="vuoto"):
        modifica_task(t["id"], titolo="  ")
    with pytest.raises(ValueError, match="Stato"):
        modifica_task(t["id"], stato="boh")


def test_task_inesistente():
    with pytest.raises(TaskInesistente):
        leggi_task(99)
    with pytest.raises(TaskInesistente):
        modifica_task(99, titolo="x")
    with pytest.raises(TaskInesistente):
        cancella_task(99)


def test_elenco_filtri_e_ordine():
    crea_task("media", "A")
    crea_task("urgente", "A", "urgente")
    crea_task("altra categoria", "B")
    chiuso = crea_task("chiuso", "A")
    modifica_task(chiuso["id"], stato="chiuso")
    in_corso = crea_task("in corso", "A", "bassa")
    modifica_task(in_corso["id"], stato="in_corso")

    assert [t["titolo"] for t in elenco_task(categoria="a")] == ["urgente", "media", "in corso"]
    assert [t["titolo"] for t in elenco_task(stato="chiusi")] == ["chiuso"]
    assert len(elenco_task(stato="tutti")) == 5
    assert [t["titolo"] for t in elenco_task(stato="in_corso")] == ["in corso"]
    assert [t["titolo"] for t in elenco_task(priorita="urgente")] == ["urgente"]
    assert [t["titolo"] for t in elenco_task(testo="categ")] == ["altra categoria"]

    categorie = {c["categoria"]: c for c in elenco_categorie()}
    assert (categorie["A"]["aperti"], categorie["A"]["urgenti_alti"], categorie["A"]["chiusi"]) == (3, 1, 1)


def test_cancella():
    t = crea_task("a", "X")
    assert cancella_task(t["id"])["titolo"] == "a"
    assert elenco_task(stato="tutti") == []
