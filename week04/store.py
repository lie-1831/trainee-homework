"""SQLite 数据访问层：只关心「数据怎么存」，不关心 HTTP。"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from typing import List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS todos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_todos_title ON todos (title);
"""


class TodoStore:
    """一个最小仓储（repository）：增、查、按关键词查。"""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def init_db(self) -> None:
        parent = os.path.dirname(os.path.abspath(self.db_path))
        os.makedirs(parent, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.executescript(SCHEMA)

    def list_todos(self, keyword: Optional[str] = None) -> List[dict]:
        sql = "SELECT id, title, done, created_at FROM todos"
        params: tuple = ()
        if keyword:
            sql += r" WHERE title LIKE ? ESCAPE '\'"
            params = (f"%{_escape_like(keyword)}%",)
        sql += " ORDER BY id"
        with closing(self._connect()) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [_row_to_dict(row) for row in rows]

    def get_todo(self, todo_id: int) -> Optional[dict]:
        sql = "SELECT id, title, done, created_at FROM todos WHERE id = ?"
        with closing(self._connect()) as conn:
            row = conn.execute(sql, (todo_id,)).fetchone()
        return _row_to_dict(row) if row is not None else None

    def create_todo(self, title: str, done: bool = False) -> dict:
        sql = "INSERT INTO todos (title, done) VALUES (?, ?)"
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(sql, (title, 1 if done else 0))
            new_id = cur.lastrowid
            row = conn.execute(
                "SELECT id, title, done, created_at FROM todos WHERE id = ?",
                (new_id,),
            ).fetchone()
        return _row_to_dict(row)


def _escape_like(text: str) -> str:
    """把 LIKE 的通配符转义掉，让用户输入的 % 和 _ 只当普通字符。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row_to_dict(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["done"] = bool(data["done"])
    return data
