"""v6：补齐输入校验和统一的错误处理 —— 请求再怪也不会把服务打崩。

和 v5 相比：
- 新增 ApiError：校验不过就 raise，在 _dispatch 里统一转成 JSON 错误响应
- 所有请求先走 _dispatch，路由集中在一个地方
- POST 逐项校验：Content-Type、Content-Length、UTF-8、JSON 语法、字段名、类型和长度（请求体上限 8 KB）
- GET 校验：未知参数、空关键词、过长关键词
- 路径不对 404，方法不对 405，意外异常兜底 500
- 响应补上 Content-Length，客户端能准确知道响应有多长
- 支持 --host / --port / --db 命令行参数；build_server() 方便测试起临时服务
"""

import argparse
import json
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from store import TodoStore

MAX_TITLE_LEN = 200
MAX_KEYWORD_LEN = 50
MAX_BODY_BYTES = 8 * 1024


class ApiError(Exception):
    """业务层主动抛出的错误：带 HTTP 状态码、机器可读的 code 和给人看的 message。"""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class Handler(BaseHTTPRequestHandler):
    store = None  # 由 build_server 注入

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method):
        try:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"

            if path == "/todos":
                if method == "GET":
                    self._list_todos(parse_qs(parsed.query, keep_blank_values=True))
                elif method == "POST":
                    self._create_todo()
                else:
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /todos")
            elif path.startswith("/todos/"):
                todo_id = self._parse_id(path.rsplit("/", 1)[-1])
                if method != "GET":
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed",
                                   f"{method} 不支持 /todos/{{id}}")
                self._get_todo(todo_id)
            else:
                raise ApiError(HTTPStatus.NOT_FOUND, "not_found", f"没有这个路径：{path}")

        except ApiError as err:
            # 预期内的错误：按约定返回 400/404/405 等
            self._send_json(err.status, {"error": err.message, "code": err.code})
        except Exception as exc:  # 兜底，绝不能让异常把连接裸断
            self.log_error("unhandled exception: %r", exc)
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR,
                            {"error": "服务器内部错误", "code": "internal_error"})

    # ---- 各端点实现 ----
    def _list_todos(self, query):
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

    def _get_todo(self, todo_id):
        todo = self.store.get_todo(todo_id)
        if todo is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "todo_not_found", f"id={todo_id} 的待办不存在")
        self._send_json(HTTPStatus.OK, todo)

    def _create_todo(self):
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
        self._send_json(HTTPStatus.CREATED, todo)

    # ---- 请求体 / 参数解析 ----
    def _read_json_body(self):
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
    def _parse_id(raw):
        try:
            todo_id = int(raw)
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_id", f"id 必须是整数：{raw!r}")
        if todo_id <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_id", "id 必须是正整数")
        return todo_id

    # ---- 响应 ----
    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s %s\n" % (self.log_date_time_string(),
                                           self.address_string(), fmt % args))


def build_server(host, port, db_path):
    """建库 + 绑定端口；测试里也用它（port=0 让系统分配空闲端口）。"""
    store = TodoStore(db_path)
    store.init_db()
    handler = type("BoundHandler", (Handler,), {"store": store})
    return ThreadingHTTPServer((host, port), handler)


def main():
    parser = argparse.ArgumentParser(description="待办清单服务（标准库版）")
    parser.add_argument("--host", default=os.environ.get("TODO_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("TODO_PORT", "8000")))
    parser.add_argument("--db", default=os.environ.get("TODO_DB", "todos.db"))
    args = parser.parse_args()

    httpd = build_server(args.host, args.port, args.db)
    host, port = httpd.server_address[:2]
    print(f"v6 启动：http://{host}:{port}（数据库：{os.path.abspath(args.db)}）")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n收到 Ctrl-C，正在关闭…")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
