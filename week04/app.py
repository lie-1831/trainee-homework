"""v1：最简版待办服务 —— 数据放在内存里，先把 HTTP 跑通。

能做的事：
- GET  /todos  返回所有待办
- POST /todos  新增一条待办

还没做的事：
- 数据存在内存里，重启就没了
- 没有过滤、没有校验、没有错误处理
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

todos = []    # 所有待办，存在内存里
next_id = 1   # 下一条待办的 id


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(todos, ensure_ascii=False).encode("utf-8"))

    def do_POST(self):
        global next_id
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length).decode("utf-8"))

        todo = {"id": next_id, "title": data["title"], "done": False}
        next_id += 1
        todos.append(todo)

        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(todo, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    print("v1 启动：http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
