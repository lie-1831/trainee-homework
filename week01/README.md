# 第 1 周 · 命令行与 Git

截止：2026-12-09 23:59（北京时间）

## 要交什么

一个 shell 脚本：统计某个文件夹里有多少个 `.txt` 文件。

- 脚本文件放在这里，比如 `count_txt.sh`
- 在下面写清楚怎么运行、运行结果是什么

## 我的说明

### 1.做了什么

一个 shell 脚本：`CountTxt.sh`，统计当前文件夹内 `'.txt'` 文件的数量。

```bash
#!/bin/bash
count=$(find . -type f -name "*.txt" -print0 | tr -cd '\0' | wc -c)
echo "文件夹内 txt 数量：$count"
```

### 2.怎么运行

1.创建`CountTxt.sh`脚本

```bash
cat << EOF > CountTxt.sh
#!/bin/bash
count=$(find . -type f -name "*.txt" -print0 | tr -cd '\0' | wc -c)
echo "文件夹内 txt 数量：$count"
EOF
```

2.给文件增加可执行权限

```bash
chmod +x count_txt.sh
```

3.执行脚本

```bash
./CountTxt.sh
```

### 3.遇到的问题

#### 问题 1：文件名包含空格、换行、特殊字符，拆分出错

当前目录有一个文件名叫 `hello world.txt`（中间带空格），ls 输出一行是这个文件名，这个场景下 `wc -l` 刚好还行；
但如果有文件名为：

```plain
my
file.txt
```

文件名内部自带换行，`ls` 会输出两行，`wc -l` 统计行数就会多计数，明明只有 1 个文件，统计成 2。

```bash
#"-print0" 使用 "\0" 作为分隔符，不再靠换行分割文件，就不怕文件名里面带换行。

-print0 | tr -cd '\0' | wc -c
```

#### 问题 2：匹配到目录

如果存在一个文件夹名字叫 `test.txt`，`ls *.txt` 也会把这个目录列出来，本意只想统计文件，结果把目录也算进去。

```bash
-type f 的含义：只匹配普通文件。
```

#### 问题 3：通配符没有匹配到任何 txt 文件时报错

目录里没有 `*.txt`，`ls *.txt` 直接报错 `No such file or directory`，脚本异常。

![alt text](image.png)![alt text](image-1.png)![alt text](image-2.png)