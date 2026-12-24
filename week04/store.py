"""v6：数据访问层 —— 和 v5 相同，只多了一处：create_todo 支持 done 参数。

v6 的 POST 会校验 done 字段并把它传下来，所以这里要多接一个参数。
"""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS todos (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT    NOT NULL,
    done  INTEGER NOT NULL DEFAULT 0
);
"""


class TodoStore:
    """数据管家：增、查、按关键词查。"""

    def __init__(self, db_path):
        self.db_path = db_path

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def list_todos(self, keyword=None):
        sql = "SELECT id, title, done FROM todos"
        params = ()
        if keyword:
            sql += r" WHERE title LIKE ? ESCAPE '\'"
            params = ("%" + escape_like(keyword) + "%",)
        sql += " ORDER BY id"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [_row_to_dict(r) for r in rows]

    def get_todo(self, todo_id):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, title, done FROM todos WHERE id = ?", (todo_id,)
            ).fetchone()
        return _row_to_dict(row) if row is not None else None

    def create_todo(self, title, done=False):
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO todos (title, done) VALUES (?, ?)",
                (title, 1 if done else 0),
            )
            new_id = cur.lastrowid
            row = conn.execute(
                "SELECT id, title, done FROM todos WHERE id = ?", (new_id,)
            ).fetchone()
        return _row_to_dict(row)


def escape_like(text):
    """把 LIKE 的通配符转义掉：先转反斜杠本身，再转 % 和 _。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row_to_dict(row):
    data = dict(row)
    data["done"] = bool(data["done"])
    return data
