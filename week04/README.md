# week04 · 待办清单服务

一个只依赖 Python 标准库的待办清单服务：后端是 `http.server` + `sqlite3`，前端是一个放在浏览器里直接用的单页界面。数据存在 SQLite 文件里，重启不丢。

- 打开页面就能用：新增、勾选完成、改标题、删除、搜索、按状态筛选
- 同一套能力也都有 JSON 接口，方便用 curl 或别的程序调用
- 不需要安装任何第三方包，`python app.py` 就能跑

## 1. 目录结构

```
week04/
├── app.py              # HTTP 服务：路由、参数校验、响应、静态文件
├── store.py            # SQLite 数据访问层：增、查、改、删
├── static/
│   ├── index.html      # 页面骨架
│   ├── style.css       # 样式
│   └── app.js          # 交互逻辑（原生 JS，fetch 调接口）
└── data/todos.db       # 数据库文件，首次启动自动创建
```

分层很干净：`store.py` 只关心「数据怎么存」，不出现任何 HTTP 概念；`app.py` 只关心「请求怎么处理」，不出现任何 SQL；`static/` 里的页面只通过 `/todos` 系列接口和后台打交道。

## 2. 环境要求

- Python 3.8+
- curl（可选，用于命令行验证）

```bash
python3 --version
```

## 3. 启动

```bash
cd week04
python3 app.py --port 8000 --db data/todos.db
```

看到这三行就是起来了：

```
TodoService 已启动：http://127.0.0.1:8000
页面地址：http://127.0.0.1:8000/
数据库文件：/path/to/week04/data/todos.db
```

然后用浏览器打开 <http://127.0.0.1:8000/> 就能看到待办清单页面。

`data/` 目录和 `todos.db` 会自动创建，不需要手工建。

Windows 下把 `python3` 换成 `python`。

## 4. 也可以用环境变量配置

```bash
TODO_HOST=0.0.0.0 TODO_PORT=9000 TODO_DB=/tmp/todos.db python3 app.py
```

优先级：命令行参数 > 环境变量 > 默认值。

## 5. 页面能做什么

| 操作 | 位置 | 背后调的接口 |
|---|---|---|
| 看全部待办 | 打开页面 | `GET /todos` |
| 新增一条 | 顶部输入框，回车或点「添加」 | `POST /todos` |
| 勾选完成 / 取消完成 | 每条前面的复选框 | `PATCH /todos/{id}` `{"done": true/false}` |
| 改标题 | 该行右侧的「编辑」→ 回车保存，Esc 取消 | `PATCH /todos/{id}` `{"title": "..."}` |
| 删除 | 该行右侧的「删除」 | `DELETE /todos/{id}` |
| 搜索 | 「搜索待办」输入框，输入后自动查 | `GET /todos?q=关键词` |
| 按状态筛选 | 全部 / 未完成 / 已完成 | 页面本地过滤 |

几点细节：

- 顶部统计实时显示「共 N 条，已完成 M」；
- 带关键词却一条都没匹配时，接口回 `404 no_match`，页面按「没有匹配的待办」展示空状态，不算错误；
- 空标题、空修改不会提交，页面底部会出现一条轻提示；
- 接口报错时（服务没起、标题超长等），页面底部会弹出后端返回的 `error` 文案。

## 6. 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端页面（`static/index.html`） |
| GET | `/static/<文件>` | 静态文件（`app.js`、`style.css`） |
| GET | `/todos` | 全部待办，返回 `{"total": N, "items": [...]}` |
| GET | `/todos?q=关键词` | 按标题过滤 |
| GET | `/todos/{id}` | 查单条 |
| POST | `/todos` | 新增，成功返回 `201` + 新对象 |
| PATCH | `/todos/{id}` | 部分更新，只改传进来的 `title` / `done` |
| DELETE | `/todos/{id}` | 删除，成功返回 `204 No Content` |
| GET | `/healthz` | 健康检查 |

每条待办的样子：

```json
{"id": 1, "title": "buy milk", "done": false, "created_at": "2026-12-31T05:52:24Z"}
```

状态码约定：

- `200` 读取 / 更新成功
- `201` 创建成功（响应头带 `Location: /todos/{id}`）
- `204` 删除成功（无响应体）
- `400` 请求格式不对（JSON 语法错、缺字段、类型错、空关键词、未支持的参数、空 PATCH 等）
- `404` 资源不存在（id 不存在、路径不存在、**关键词无匹配**、静态文件不存在）
- `405` 该路径不支持这个方法
- `413` 请求体超过 8 KB
- `500` 服务端内部错误

错误响应统一是：

```json
{"error": "给人看的说明", "code": "机器可读的代码"}
```

> 说明：「带 `q` 但零匹配」返回 404；「不带 `q` 而库里本来就空」返回 200 + 空数组。

### 请求校验规则

- `Content-Type` 必须是 `application/json`，请求体不超过 8 KB，必须是 UTF-8 编码的 JSON 对象
- `POST` / `PATCH` 只接受 `title`、`done` 两个字段，多传字段会 400
- `title` 是非空字符串，去掉首尾空白后最多 200 个字符
- `done` 必须是布尔值（`true` / `false`，不是 `"true"`）
- `PATCH` 至少传 `title` 或 `done` 其中一个，只改传了的字段
- 查询参数只接受 `q`，不能是空字符串，最多 50 个字符

### 静态文件的安全处理

`/static/` 只允许读 `static/` 目录里的文件：路径里带 `..` 的直接 404，目录里没有的文件 404，`/static/../app.py` 拿不到源码。

## 7. curl 示例

```bash
# 健康检查
curl -s http://127.0.0.1:8000/healthz

# 查全部
curl -s http://127.0.0.1:8000/todos

# 新增一条
curl -s -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d '{"title":"buy milk"}'

# 新增一条（已完成）
curl -s -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d '{"title":"write report","done":true}'

# 按关键词过滤
curl -s "http://127.0.0.1:8000/todos?q=milk"

# 查单条
curl -s http://127.0.0.1:8000/todos/1

# 勾选完成
curl -s -X PATCH http://127.0.0.1:8000/todos/1 -H "Content-Type: application/json" -d '{"done":true}'

# 改标题
curl -s -X PATCH http://127.0.0.1:8000/todos/1 -H "Content-Type: application/json" -d '{"title":"buy oat milk"}'

# 删除（204，无响应体）
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE http://127.0.0.1:8000/todos/1

# 看状态码（-i 打印响应头，-w 打印状态码）
curl -s -i http://127.0.0.1:8000/todos/999
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/todos/999

# 400 示例：JSON 缺 title
curl -s -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d '{"done":true}'

# 400 示例：Content-Type 不对
curl -s -X POST http://127.0.0.1:8000/todos -H "Content-Type: text/plain" -d '{"title":"x"}'

# 404 示例：关键词无匹配
curl -s "http://127.0.0.1:8000/todos?q=nothinghere"

# 页面和静态文件
curl -s -o /dev/null -w "%{http_code} %{content_type}\n" http://127.0.0.1:8000/
curl -s -o /dev/null -w "%{http_code} %{content_type}\n" http://127.0.0.1:8000/static/app.js
```

### 中文标题怎么发

Windows 的 PowerShell / cmd 会把命令里的中文按本地 ANSI 编码（GBK）输出，
服务端按 UTF-8 解码时就会失败，拿到的响应是：

```json
{"error": "请求体必须是 UTF-8", "code": "invalid_encoding"}
```

这不是服务端的 bug，是终端编码问题。三种绕法：

**① 用 JSON 的 Unicode 转义**（最通用，任何终端都行）

```bash
curl -s -X POST http://127.0.0.1:8000/todos \
  -H "Content-Type: application/json" \
  -d '{"title":"\u4e70\u725b\u5976"}'
```

`\u4e70\u725b\u5976` 就是「买牛奶」。

**② 把请求体写成 UTF-8 文件，再用 `--data-binary @文件`**

```bash
# 先用能写 UTF-8 的编辑器保存 payload.json，内容：{"title":"买牛奶"}
curl -s -X POST http://127.0.0.1:8000/todos \
  -H "Content-Type: application/json" \
  --data-binary @payload.json
```

**③ 在 Linux / macOS / Git Bash 下直接写中文**，正常就是 UTF-8。

用页面上的输入框则没有这个问题，浏览器发出去的一定是 UTF-8。

## 8. 查看数据库

```bash
sqlite3 data/todos.db "select id, title, done, created_at from todos;"
sqlite3 data/todos.db ".schema"
```

表结构：

```sql
CREATE TABLE IF NOT EXISTS todos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_todos_title ON todos (title);
```

- `done` 在库里是 `0/1`，接口返回时转成 `true/false`
- `created_at` 由数据库自己填，ISO 8601 UTC 格式
- 连接开了 WAL 日志模式，读写并发更友好

## 9. 验证「重启不丢数据」

```bash
# 1) 启动、插一条
python3 app.py --port 8000 --db data/todos.db
curl -s -X POST http://127.0.0.1:8000/todos \
  -H "Content-Type: application/json" -d '{"title":"buy milk"}'

# 2) Ctrl-C 停掉服务

# 3) 再启动
python3 app.py --port 8000 --db data/todos.db

# 4) 数据还在
curl -s http://127.0.0.1:8000/todos
```

也可以直接在页面上加一条，Ctrl-C 重启后再刷新页面，那条还在。
