# 第 2 周 · Python 入门

截止：2026-12-16 23:59（北京时间）

## 要交什么

一个 Python 脚本：读一个 JSON 通讯录文件，按部门统计人数后打印出来。

- 脚本和你用来测试的 JSON 文件都放在这里
- 在下面贴一次运行的输出

## 我的说明

### 1.做了什么

一个 Python 脚本：读一个 JSON 通讯录文件，按部门统计人数后打印出来。

#### 实现逻辑

脚本的核心是一次数据形态的转换：JSON 文件 → Python 列表 → 计数字典 → 排序后的列表 → 终端文本。

`count_by_department(filename)` 管「文件进来，字典出去」，读文件、建空字典、循环累加。

`main()` 只管「字典进来，文本出去」，负责参数校验、排序、格式化打印。

`counts[dept] = counts.get(dept, 0) + 1` 是脚本算法核心。

`dict.get(dept, 0)` 在部门首次出现时返回默认值 0，之后返回已存的人数，加一后再写回同一个键。避免了「先判断键是否存在、不存在则初始化」的三行写法，也是 Python 里统计频次的标准惯用法。配上 person.get("department", "未知部门") 这层默认值，整条循环不需要任何 if 分支。

`sorted(counts.items(), key=lambda item: item[1], reverse=True)` 负责排序，字典本身无序，`.items()` 把它拆成 (部门, 人数) 二元组，`item[1]` 取出人数作为排序键，`reverse=True` 让多的在前。

### 2.怎么运行

```bash
#在命令行里运行:
python dept_stats.py contacts.json
```

### 3.运行后的输出

![alt text](<屏幕截图 2026-12-12 234721.png>)
