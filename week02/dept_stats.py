import json
import sys


def count_by_department(filename):
    """读取通讯录，返回 {部门名: 人数}"""

    # 读文件（utf-8 防止中文乱码，with 会自动关闭文件）
    with open(filename, encoding="utf-8") as f:
        contacts = json.load(f)

    # 用来存放统计结果
    counts = {}

    # 逐个联系人累加人数
    for person in contacts:
        # 取部门名，字段不存在时用"未知部门"
        dept = person.get("department", "未知部门")

        # 该部门人数 +1；counts.get(dept, 0) 表示没有这个部门时按 0 算
        counts[dept] = counts.get(dept, 0) + 1

    return counts


def main():
    """检查参数、统计、打印"""

    # 命令行参数应为 2 个：脚本名 + 文件名
    if len(sys.argv) != 2:
        print("用法: python dept_stats.py <通讯录.json>")
        return

    # 统计
    counts = count_by_department(sys.argv[1])

    # 空通讯录则提示后结束
    if not counts:
        print("通讯录里没有联系人。")
        return

    # 按人数从多到少排序，逐行打印
    for dept, count in sorted(counts.items(), key=lambda item: item[1], reverse=True):
        print(dept + ": " + str(count) + " 人")

    # 打印总人数
    print("总计: " + str(sum(counts.values())) + " 人")


main()
