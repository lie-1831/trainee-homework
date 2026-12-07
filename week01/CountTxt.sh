#!/bin/bash
count=$(find . -type f -name "*.txt" -print0 | tr -cd '\0' | wc -c)
echo "文件夹内 txt 数量：$count"