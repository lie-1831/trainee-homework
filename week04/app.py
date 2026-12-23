"""v5：HTTP 层 —— 只负责收请求、找路由、回响应；数据的事全部交给 store.py。"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from store import TodoStore


class Handler(BaseHTTPRequestHandler):
    store = None   # 由 __main__ 里赋值

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/todos":
            keyword = parse_qs(parsed.query).get("q", [None])[0]
            todos = self.store.list_todos(keyword)
            if keyword and not todos:
                self._send(404, {"error": "没有匹配的待办"})
                return
            self._send(200, {"total": len(todos), "items": todos})
        elif path.startswith("/todos/"):
            raw = path.split("/")[-1]
            try:
                todo_id = int(raw)
            except ValueError:
                self._send(400, {"error": "id 必须是整数"})
                return
            todo = self.store.get_todo(todo_id)
            if todo is None:
                self._send(404, {"error": "待办不存在"})
                return
            self._send(200, todo)
        else:
            self._send(404, {"error": "没有这个路径"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        todo = self.store.create_todo(data["title"])
        self._send(201, todo)

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    store = TodoStore("todos.db")
    store.init_db()
    Handler.store = store
    print("v5 启动：http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
