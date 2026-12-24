# week04 · 待办清单服务

只依赖 Python 标准库的待办清单 HTTP 服务，数据存 SQLite，重启不丢。

## 1. 环境要求

- Python 3.8+
- curl（用于手工验证，可选）

```bash
python3 --version
```

## 2. 启动

```bash
cd week04
python3 app.py --port 8000 --db data/todos.db
```

![alt text](启动服务.png)

看到下面两行就是起来了：

```
TodoService 已启动：http://127.0.0.1:8000
数据库文件：/path/to/week04/data/todos.db
```

`data/` 目录和 `todos.db` 会自动创建，不需要手工建。

Windows 下把 `python3` 换成 `python`。

## 3. 也可以用环境变量配置

```bash
TODO_HOST=0.0.0.0 TODO_PORT=9000 TODO_DB=/tmp/todos.db python3 app.py
```

优先级：命令行参数 > 环境变量 > 默认值。

## 4. 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/todos` | 全部待办 |
| GET | `/todos?q=关键词` | 按标题过滤 |
| GET | `/todos/{id}` | 查单条 |
| POST | `/todos` | 新增 |
| GET | `/healthz` | 健康检查 |

状态码约定：

- `200` 读取成功
- `201` 创建成功（响应头带 `Location`）
- `400` 请求格式不对（JSON 语法错、缺字段、类型错、空关键词、未支持的参数）
- `404` 资源不存在（id 不存在、路径不存在、**关键词无匹配**）
- `405` 该路径不支持这个方法
- `413` 请求体超过 8 KB
- `500` 服务端内部错误

> 说明：「带 `q` 但零匹配」返回 404（题目要求）；「不带 `q` 而库里本来就空」返回 200 + 空数组。

## 5. curl 示例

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

# 看状态码（-i 打印响应头，-w 打印状态码）
curl -s -i http://127.0.0.1:8000/todos/999
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/todos/999

# 400 示例：JSON 缺 title
curl -s -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d '{"done":true}'

# 400 示例：Content-Type 不对
curl -s -X POST http://127.0.0.1:8000/todos -H "Content-Type: text/plain" -d '{"title":"x"}'

# 404 示例：关键词无匹配
curl -s "http://127.0.0.1:8000/todos?q=nothinghere"
```

![alt text](curl示例.png)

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

## 6. 查看数据库

```bash
sqlite3 data/todos.db "select id, title, done, created_at from todos;"
sqlite3 data/todos.db ".schema"
```

![alt text](查看数据库.png)

## 7. 跑测试

```bash
cd week04
python3 -m unittest test_app -v
```

![alt text](测试.png)

## 8. 验证「重启不丢数据」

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

![alt text](重启验证-1.png)
![alt text](重启验证-2.png)