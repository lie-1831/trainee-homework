"""v3：加上按关键词过滤 —— 支持 GET /todos?q=关键词。

和 v2 相比：
- GET 带 ?q=xxx 时，只返回标题里包含 xxx 的待办
- 一条都没匹配上时，返回 404

这一版的写法还很粗糙：
- 把关键词直接拼进 SQL 字符串（v4 会改成参数化查询）
- 仍然没有输入校验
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


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        keyword = parse_qs(parsed.query).get("q", [None])[0]

        with connect() as conn:
            if keyword:
                # 注意：这里直接把 keyword 拼进了 SQL —— 能跑，但不安全，v4 会改掉
                sql = ("SELECT id, title, done FROM todos "
                       "WHERE title LIKE '%" + keyword + "%' ORDER BY id")
                rows = conn.execute(sql).fetchall()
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
    print("v3 启动：http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
