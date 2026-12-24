"""接口测试：用标准库 unittest 起一个真实 HTTP 服务再打请求。

运行：python -m unittest test_app -v
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from app import build_server


class TodoApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.tmpdir, "test.db")
        cls.httpd = build_server("127.0.0.1", 0, cls.db_path)  # 端口 0 = 系统分配
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        os.remove(cls.db_path)
        os.rmdir(cls.tmpdir)

    def call(self, method, path, body=None, raw=None, ctype="application/json"):
        url = f"http://127.0.0.1:{self.port}{path}"
        if raw is not None:
            data = raw.encode("utf-8") if isinstance(raw, str) else raw
        elif body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        else:
            data = None
        req = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", ctype)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_create_and_list(self):
        status, body = self.call("POST", "/todos", {"title": "写测试"})
        self.assertEqual(status, 201)
        self.assertEqual(body["title"], "写测试")
        self.assertFalse(body["done"])
        status, body = self.call("GET", "/todos")
        self.assertEqual(status, 200)
        self.assertIn("写测试", [t["title"] for t in body["items"]])

    def test_filter_hit_and_miss(self):
        self.call("POST", "/todos", {"title": "买咖啡"})
        status, body = self.call("GET", "/todos?q=%E5%92%96%E5%95%A1")  # q=咖啡
        self.assertEqual(status, 200)
        self.assertTrue(all("咖啡" in t["title"] for t in body["items"]))
        status, _ = self.call("GET", "/todos?q=zzzz")
        self.assertEqual(status, 404)

    def test_bad_requests_return_400(self):
        self.assertEqual(self.call("POST", "/todos", raw="{oops")[0], 400)
        self.assertEqual(self.call("POST", "/todos", {"done": True})[0], 400)
        self.assertEqual(self.call("POST", "/todos", raw="{}", ctype="text/plain")[0], 400)
        self.assertEqual(self.call("GET", "/todos?q=")[0], 400)
        self.assertEqual(self.call("GET", "/todos?limit=1")[0], 400)
        self.assertEqual(self.call("GET", "/todos/abc")[0], 400)

    def test_not_found_and_method_not_allowed(self):
        self.assertEqual(self.call("GET", "/todos/99999")[0], 404)
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("PUT", "/todos", {"title": "x"})[0], 405)


if __name__ == "__main__":
    unittest.main(verbosity=2)
