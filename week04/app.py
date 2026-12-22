"""v4：把 SQL 拼字符串改成参数化查询，并处理 LIKE 的通配符。

v3 的两个问题：
1. 关键词直接拼进 SQL —— 搜 `' OR 1=1 --` 会把全表拖出来（SQL 注入）
2. 关键词里的 % 和 _ 会被 LIKE 当成通配符 —— 搜 100% 会把 100 元也搜出来

v4 的改法：
1. 用 ? 占位符，把关键词作为参数单独传给 execute
2. 写一个 _escape_like 把 %、_、\\ 转义，SQL 里配 ESCAPE '\\'
"""

import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

DB_PATH = "todos.db"


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id    INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT    NOT NULL,
                done  INTEGER NOT NULL DEFAULT 0
            )
        """)


def escape_like(text):
    """把 LIKE 的通配符转义掉：先转反斜杠本身，再转 % 和 _。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        keyword = parse_qs(parsed.query).get("q", [None])[0]

        with connect() as conn:
            if keyword:
                # 参数化查询：SQL 里写 ?，值通过第二个参数传
                sql = ("SELECT id, title, done FROM todos "
                       "WHERE title LIKE ? ESCAPE '\\' ORDER BY id")
                rows = conn.execute(sql, ("%" + escape_like(keyword) + "%",)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, title, done FROM todos ORDER BY id"
                ).fetchall()

        todos = [{"id": r["id"], "title": r["title"], "done": bool(r["done"])}
                 for r in rows]

        if keyword and not todos:
            self._send(404, {"error": "没有匹配的待办"})
            return
        self._send(200, todos)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length).decode("utf-8"))

        with connect() as conn:
            cur = conn.execute(
                "INSERT INTO todos (title) VALUES (?)", (data["title"],)
            )
            new_id = cur.lastrowid
            row = conn.execute(
                "SELECT id, title, done FROM todos WHERE id = ?", (new_id,)
            ).fetchone()

        todo = {"id": row["id"], "title": row["title"], "done": bool(row["done"])}
        self._send(201, todo)

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    init_db()
    print("v4 启动：http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
