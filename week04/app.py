#!/usr/bin/env python3
"""待办清单服务：只依赖 Python 标准库（http.server + sqlite3）。

启动：python app.py --port 8000 --db data/todos.db
页面：http://127.0.0.1:8000/         （static/ 下的单页前端）
接口：GET /todos、GET /todos?q=关键词、GET /todos/{id}、POST /todos、
      PATCH /todos/{id}、DELETE /todos/{id}、GET /healthz
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from store import TodoStore

MAX_TITLE_LEN = 200
MAX_KEYWORD_LEN = 50
MAX_BODY_BYTES = 8 * 1024

# 静态资源目录：和 app.py 同级的 static/，不受启动时所在目录影响
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class ApiError(Exception):
    """业务层主动抛出的错误：带 HTTP 状态码 + 机器可读 code + 人话 message。"""

    def __init__(self, status: HTTPStatus, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class TodoHandler(BaseHTTPRequestHandler):
    server_version = "TodoService/1.0"
    protocol_version = "HTTP/1.1"
    store: TodoStore = None  # type: ignore[assignment]  # 由 build_server 注入

    # ---- HTTP 方法入口：全部收敛到 _dispatch ----
    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        try:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"

            if path == "/":
                if method != "GET":
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /")
                self._serve_static("index.html")
            elif path.startswith("/static/"):
                if method != "GET":
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /static/...")
                self._serve_static(path[len("/static/"):])
            elif path == "/todos":
                if method == "GET":
                    self._list_todos(parse_qs(parsed.query, keep_blank_values=True))
                elif method == "POST":
                    self._create_todo()
                else:
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /todos")
            elif path.startswith("/todos/"):
                todo_id = self._parse_id(path.rsplit("/", 1)[-1])
                if method == "GET":
                    self._get_todo(todo_id)
                elif method == "PATCH":
                    self._update_todo(todo_id)
                elif method == "DELETE":
                    self._delete_todo(todo_id)
                else:
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /todos/{{id}}")
            elif path == "/healthz":
                if method != "GET":
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /healthz")
                self._send_json(HTTPStatus.OK, {"status": "ok"})
            else:
                raise ApiError(HTTPStatus.NOT_FOUND, "not_found", f"没有这个路径：{path}")

        except ApiError as err:
            # 预期内的错误：按约定返回 400/404/405 等
            self._send_json(err.status, {"error": err.message, "code": err.code})
        except Exception as exc:  # noqa: BLE001  # 兜底，绝不能让异常把连接裸断
            self.log_error("unhandled exception: %r", exc)
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR,
                            {"error": "服务器内部错误", "code": "internal_error"})

    # ---- 各端点实现 ----
    def _list_todos(self, query: dict) -> None:
        unknown = set(query) - {"q"}
        if unknown:
            raise ApiError(HTTPStatus.BAD_REQUEST, "unknown_query_param",
                           f"不支持的查询参数：{', '.join(sorted(unknown))}")

        keyword = query["q"][0] if "q" in query else None
        if keyword is not None:
            keyword = keyword.strip()
            if not keyword:
                raise ApiError(HTTPStatus.BAD_REQUEST, "empty_query", "q 不能为空字符串")
            if len(keyword) > MAX_KEYWORD_LEN:
                raise ApiError(HTTPStatus.BAD_REQUEST, "query_too_long",
                               f"q 最多 {MAX_KEYWORD_LEN} 个字符")

        todos = self.store.list_todos(keyword)
        if keyword and not todos:
            # 带关键词却一条都没匹配上 —— 用 404 明确表达「查不到」
            raise ApiError(HTTPStatus.NOT_FOUND, "no_match", f"没有匹配「{keyword}」的待办")

        self._send_json(HTTPStatus.OK, {"total": len(todos), "items": todos})

    def _get_todo(self, todo_id: int) -> None:
        todo = self.store.get_todo(todo_id)
        if todo is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "todo_not_found", f"id={todo_id} 的待办不存在")
        self._send_json(HTTPStatus.OK, todo)

    def _update_todo(self, todo_id: int) -> None:
        """PATCH /todos/{id}：部分更新，只改传进来的字段（title / done）。"""
        payload = self._read_json_body()

        if not isinstance(payload, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_payload", "请求体必须是 JSON 对象")
        unknown = set(payload) - {"title", "done"}
        if unknown:
            raise ApiError(HTTPStatus.BAD_REQUEST, "unknown_field",
                           f"不支持的字段：{', '.join(sorted(unknown))}")
        if not payload:
            raise ApiError(HTTPStatus.BAD_REQUEST, "empty_patch", "至少传 title 或 done 中的一个")

        title = payload.get("title")
        if title is not None:
            if not isinstance(title, str) or not title.strip():
                raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_title", "title 必须是非空字符串")
            title = title.strip()
            if len(title) > MAX_TITLE_LEN:
                raise ApiError(HTTPStatus.BAD_REQUEST, "title_too_long",
                               f"title 最多 {MAX_TITLE_LEN} 个字符")

        done = payload.get("done")
        if done is not None and not isinstance(done, bool):
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_done", "done 必须是布尔值")

        todo = self.store.update_todo(todo_id, title=title, done=done)
        if todo is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "todo_not_found", f"id={todo_id} 的待办不存在")
        self._send_json(HTTPStatus.OK, todo)

    def _delete_todo(self, todo_id: int) -> None:
        """DELETE /todos/{id}：删掉返回 204 No Content（无响应体）。"""
        if not self.store.delete_todo(todo_id):
            raise ApiError(HTTPStatus.NOT_FOUND, "todo_not_found", f"id={todo_id} 的待办不存在")
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def _create_todo(self) -> None:
        payload = self._read_json_body()

        if not isinstance(payload, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_payload", "请求体必须是 JSON 对象")
        unknown = set(payload) - {"title", "done"}
        if unknown:
            raise ApiError(HTTPStatus.BAD_REQUEST, "unknown_field",
                           f"不支持的字段：{', '.join(sorted(unknown))}")

        title = payload.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_title", "title 必须是非空字符串")
        title = title.strip()
        if len(title) > MAX_TITLE_LEN:
            raise ApiError(HTTPStatus.BAD_REQUEST, "title_too_long",
                           f"title 最多 {MAX_TITLE_LEN} 个字符")

        done = payload.get("done", False)
        if not isinstance(done, bool):
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_done", "done 必须是布尔值")

        todo = self.store.create_todo(title, done)
        self._send_json(HTTPStatus.CREATED, todo,
                        extra_headers={"Location": f"/todos/{todo['id']}"})

    # ---- 静态文件（前端单页） ----
    def _serve_static(self, name: str) -> None:
        """把 static/ 下的文件发出去；不允许 .. 之类跑出目录的路径。"""
        if not name or name.startswith("/") or "\\" in name or ".." in name.split("/"):
            raise ApiError(HTTPStatus.NOT_FOUND, "not_found", "没有这个文件")

        full = os.path.realpath(os.path.join(STATIC_DIR, name))
        if not full.startswith(os.path.realpath(STATIC_DIR) + os.sep) or not os.path.isfile(full):
            raise ApiError(HTTPStatus.NOT_FOUND, "not_found", f"没有这个文件：{name}")

        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"

        with open(full, "rb") as fp:
            body = fp.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    # ---- 请求体 / 参数解析 ----
    def _read_json_body(self) -> object:
        ctype = self.headers.get("Content-Type", "")
        if not ctype.lower().startswith("application/json"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "unsupported_content_type",
                           "Content-Type 必须是 application/json")

        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ApiError(HTTPStatus.BAD_REQUEST, "missing_content_length", "缺少 Content-Length")
        try:
            length = int(raw_len)
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_content_length",
                           "Content-Length 不是整数")
        if length <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "empty_body", "请求体不能为空")
        if length > MAX_BODY_BYTES:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "body_too_large",
                           f"请求体最大 {MAX_BODY_BYTES} 字节")

        raw = self.rfile.read(length)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_encoding", "请求体必须是 UTF-8")

        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_json", f"JSON 解析失败：{exc.msg}")

    @staticmethod
    def _parse_id(raw: str) -> int:
        try:
            todo_id = int(raw)
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_id", f"id 必须是整数：{raw!r}")
        if todo_id <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_id", "id 必须是正整数")
        return todo_id

    # ---- 响应 ----
    def _send_json(self, status: HTTPStatus, payload: object,
                   extra_headers: dict | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[%s] %s %s\n" % (self.log_date_time_string(),
                                           self.address_string(), fmt % args))


def build_server(host: str, port: int, db_path: str) -> ThreadingHTTPServer:
    """建库 + 绑定端口；测试里也用它（port=0 让系统分配空闲端口）。"""
    store = TodoStore(db_path)
    store.init_db()
    handler = type("BoundTodoHandler", (TodoHandler,), {"store": store})
    return ThreadingHTTPServer((host, port), handler)


def main() -> int:
    parser = argparse.ArgumentParser(description="待办清单服务（标准库版）")
    parser.add_argument("--host", default=os.environ.get("TODO_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("TODO_PORT", "8000")))
    parser.add_argument("--db", default=os.environ.get("TODO_DB", "data/todos.db"))
    args = parser.parse_args()

    httpd = build_server(args.host, args.port, args.db)
    host, port = httpd.server_address[:2]
    print(f"TodoService 已启动：http://{host}:{port}")
    print(f"页面地址：http://{host}:{port}/")
    print(f"数据库文件：{os.path.abspath(args.db)}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n收到 Ctrl-C，正在关闭…")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
