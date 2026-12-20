"""v2：把数据存进 SQLite —— 重启之后数据还在。

和 v1 相比只改了一件事：待办不再放内存的 list 里，而是写进 todos.db 这个文件。

能做的事：
- GET  /todos  从数据库里读出所有待办
- POST /todos  新增一条待办，写进数据库

还没做的事：
- 没有过滤、没有校验、没有错误处理
- 表结构每次启动都重新建（用 IF NOT EXISTS 兜底）
"""

import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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
        with connect() as conn:
            rows = conn.execute("SELECT id, title, done FROM todos ORDER BY id").fetchall()
        todos = [{"id": r["id"], "title": r["title"], "done": bool(r["done"])} for r in rows]

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(todos, ensure_ascii=False).encode("utf-8"))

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
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(todo, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    init_db()
    print("v2 启动：http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
