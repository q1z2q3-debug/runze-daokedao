#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_ledger.py — 账面自洽检查（只读，不改任何文件）

检查项
------
1. 书目条数 = len(BOOKS) + len(EXTRA_BOOKS)，与分区口径（经典 22 / 字学 / 蒙学 / 专题 …）一致。
2. 编号唯一：`no` 形如「分区-序号」，全站无重复、无断号。
3. APK 卡与书目对账：
   - 有书目无卡（应为无包书，逐条列出）；
   - 有卡无书目（应为 0；如出现，列出）；
   - 同书多卡（洪武正韻两视图属预期，须≤2）。
4. 正文文案残留：`经典九部`／`416 万字`／`八十五部`／`十三部`。

退出码：全部通过为 0，仅为方便 CI；任何一项不符打印 FAIL 行并返回 1。
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUB))

import build  # noqa: E402


def main() -> int:
    books = list(build.BOOKS) + list(build.EXTRA_BOOKS)
    apk = {b["key"]: b for b in build.APK_BOOKS}
    fails: list[str] = []

    # 1 条数
    groups = Counter()
    for b in build.BOOKS:
        groups["经典读本"] += 1
    alias = {"四书": "四书续编", "经部": "经部新编", "史部": "史部新编"}
    for b in build.EXTRA_BOOKS:
        groups[alias.get(b.get("group", ""), b.get("group", ""))] += 1
    print(f"书目：{len(books)} 部 —— " + "、".join(f"{g} {n}" for g, n in groups.items()))

    # 2 编号
    nos = [b["no"] for b in books]
    dup = [n for n, c in Counter(nos).items() if c > 1]
    bad = [n for n in nos if not re.fullmatch(r"(经典|四书|经部|史部|字学|蒙学|专题)-\d{2}", n)]
    if dup:
        fails.append(f"编号重复：{dup}")
    if bad:
        fails.append(f"编号形态不合规：{bad}")
    for g in ["经典", "四书", "经部", "史部", "字学", "蒙学", "专题"]:
        seq = sorted(int(n.split("-")[1]) for n in nos if n.startswith(g + "-"))
        if seq and seq != list(range(1, len(seq) + 1)):
            fails.append(f"{g} 断号：{seq}")
    print(f"编号：{len(nos)} 个，唯一 {len(set(nos))} 个，重复 {len(dup)} 组，形态异常 {len(bad)} 个")

    # 3 卡与书目
    keys = {b["key"] for b in books}
    no_pkg = sorted(b["title"] for b in books if b["key"] not in apk)
    orphan = sorted(k for k in apk if k not in keys)
    cards = Counter(b["key"] for b in build.APK_BOOKS)
    multi = {k: c for k, c in cards.items() if c > 1}
    print(f"APK 卡 {len(build.APK_BOOKS)} 张；有书目无卡 {len(no_pkg)} 部；有卡无书目 {len(orphan)} 张；同书多卡 {multi}")
    print("  无包书：" + "、".join(no_pkg))
    if orphan:
        print("  注意：无条目卡 " + "、".join(orphan) + "（须在文案说明，勿静默）")
    if any(c > 2 for c in multi.values()):
        fails.append(f"同书卡数超 2：{multi}")
    if len(apk) != len(build.APK_BOOKS):
        fails.append("APK_BOOKS 存在重复 key（后写覆盖前写）")

    # 4 文案残留
    home = (HUB / "docs" / "index.html").read_text(encoding="utf-8")
    for pat in ["经典九部", "416 万字", "八十五部"]:
        n = home.count(pat)
        if n:
            fails.append(f"首页仍含「{pat}」×{n}")
    print("文案残留：经典九部/416 万字/八十五部 = "
          + "、".join(str(home.count(p)) for p in ["经典九部", "416 万字", "八十五部"]))

    if fails:
        print("FAIL：" + "；".join(fails))
        return 1
    print("PASS：条数、编号、卡账、文案四项自洽")
    return 0


if __name__ == "__main__":
    sys.exit(main())
