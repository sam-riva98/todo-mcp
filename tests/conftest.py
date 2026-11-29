import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import todo_mcp  # noqa: E402


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    """Ogni test lavora su un database nuovo, mai su quello vero in ~/.todo-mcp."""
    monkeypatch.setattr(todo_mcp, "DB_PATH", tmp_path / "todo.db")
    todo_mcp.init_db()
