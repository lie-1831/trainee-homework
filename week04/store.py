"""v5：把数据访问拆到单独一层 —— store.py 只管 SQL，app.py 只管 HTTP。

和 v4 相比：
- 新增 store.py：TodoStore 类，建表 / 查全部 / 查单条 / 新增 / 按关键词查
- app.py 里不再出现 SQL，所有数据操作都调 self.store
- 新增 GET /todos/{id}：查单条，找不到返回 404
- 列表响应从「数组」改成 {"total": N, "items": [...]}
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

    def create_todo(self, title):
        with self._connect() as conn:
            cur = conn.execute("INSERT INTO todos (title) VALUES (?)", (title,))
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
