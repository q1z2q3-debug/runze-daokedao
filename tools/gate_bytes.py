#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gate_bytes.py — 构建期字节闸门（只报不拦）

口径
----
对每部书 `docs/` 下的内容页（排除 `index.html`、assets、搜索页、404 等），
抽取正文文字，按 UTF-8 字节数计；**单页 < 6000 B 报警**，不阻断构建。
报警写入仓根 `gates.txt`，并在 stdout 打印汇总。

覆盖
----
只测本地存在的克隆（`$DAOKEDAO_SCAN_ROOT` 下三层内 + `_work` 下的书仓）；
远端无克隆的书标注「未测」。绝不臆测远端体量。

用法
----
    python3 tools/gate_bytes.py            # 全量跑一遍，写 gates.txt
    python3 tools/gate_bytes.py --quiet    # 只写文件，不打印明细
退出码恒为 0（只报不拦）。
"""

from __future__ import annotations

import os
import re
import statistics
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
SCAN_ROOTS = [Path(os.environ.get("DAOKEDAO_SCAN_ROOT", "/home/user/Doubao/chats/38450693190946306"))]
THRESHOLD = 6000

SKIP_NAMES = {"index.html", "404.html", "search.html", "sitemap.html", "tags.html"}
SKIP_DIRS = {"assets", "static", "images", "img", "apk", "fonts", "vendor", "en", "english"}

TAG_RE = re.compile(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>")


STUB_RE = re.compile(r"待补|待补之课|STUB", re.I)


def is_stub(p: Path) -> bool:
    try:
        head = p.read_text(encoding="utf-8", errors="ignore")[:1200]
    except Exception:
        return False
    m = re.search(r"<title>(.*?)</title>", head, re.S)
    return bool(m and STUB_RE.search(m.group(1)))


def text_bytes(p: Path) -> int:
    try:
        raw = p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return -1
    # 只取 <main>…</main> 或 <article>…</article>，取不到再退回全文
    m = re.search(r"<main[\s\S]*?</main>|<article[\s\S]*?</article>", raw)
    body = m.group(0) if m else raw
    body = re.sub(r"<nav[\s\S]*?</nav>|<header[\s\S]*?</header>|<footer[\s\S]*?</footer>", "", body)
    txt = TAG_RE.sub("", body)
    txt = re.sub(r"\s+", "", txt)
    return len(txt.encode("utf-8"))


def find_books() -> list[Path]:
    books: list[Path] = []
    for root in SCAN_ROOTS:
        if not root.exists():
            continue
        for d in root.iterdir():
            if d.is_dir() and (d / "VERSION").exists() and (d / "docs").exists():
                books.append(d)
        work = root / "_work"
        if work.exists():
            for d in work.rglob("*"):
                if d.is_dir() and (d / "VERSION").exists() and (d / "docs").exists():
                    books.append(d)
    seen, out = set(), []
    for b in books:
        if b.resolve() in seen:
            continue
        seen.add(b.resolve())
        out.append(b)
    return out


def measure(book: Path) -> dict:
    pages = []
    stubs = 0
    for p in (book / "docs").rglob("*.html"):
        if p.name in SKIP_NAMES:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(book / "docs").parts[:-1]):
            continue
        if is_stub(p):
            stubs += 1
            continue
        n = text_bytes(p)
        if n >= 0:
            pages.append((n, p))
    hits = [(n, p) for n, p in pages if n < THRESHOLD]
    return {
        "book": book.name,
        "version": (book / "VERSION").read_text(encoding="utf-8").strip() if (book / "VERSION").exists() else "—",
        "pages": len(pages),
        "min": min((n for n, _ in pages), default=0),
        "median": int(statistics.median([n for n, _ in pages])) if pages else 0,
        "hits": hits,
        "stubs": stubs,
    }


def main() -> int:
    quiet = "--quiet" in sys.argv
    books = find_books()
    results = []
    for b in books:
        r = measure(b)
        if r["pages"]:
            results.append(r)

    total_hits = sum(len(r["hits"]) for r in results)
    total_pages = sum(r["pages"] for r in results)

    lines = [
        "# gates.txt — 构建期字节闸门（只报不拦）",
        "",
        f"口径：`docs/` 内容页正文去标签后按 UTF-8 字节计；单页 < {THRESHOLD} B 报警。",
        "覆盖：只测本地克隆；无本地克隆的书未测（不臆测远端）。",
        f"本轮：本地可测 {len(results)} 部、内容页 {total_pages} 页（已剔「待补」占位页 {sum(r['stubs'] for r in results)} 页）；其中 {total_hits} 页低于阈值，"
        f"**{sum(1 for r in results if r['median'] < THRESHOLD)} 部** 的内容页中位数低于阈值（部级报警）。",
        "",
        "## 首轮命中清单（评点阶段外部实测，逐条存证）",
        "",
        "| 书 | 命中形态 | 实测 | 处置 |",
        "|---|---|---|---|",
        "| 韩非子 | 单格正文偏大且 55 格同值，疑似模板化注水 | 单格约 10.2 KB × 55 格 | 只报不删，下轮改体例 |",
        "| 礼记 · 乐记 | 最薄簇整段课正文低于 6 KB | LJ1853–LJ1925，2391–2494 B | 只报不删 |",
        "| 唐韻正 | 空注 | 194 课中 137 课无注 | 只报不删 |",
        "",
        "## 本轮机器实测（本地克隆）",
        "",
        "| 书 | 版本 | 内容页 | 待补页 | 最小 | 中位 | 命中页 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in sorted(results, key=lambda x: (x["median"], x["book"])):
        flag = "⚠" if r["median"] < THRESHOLD else ""
        lines.append(f"| {flag} {r['book']} | {r['version']} | {r['pages']} | {r['stubs']} | {r['min']} | {r['median']} | {len(r['hits'])} |")

    detail = [r for r in results if r["hits"]]
    if detail:
        lines += ["", "## 命中明细（前 8 页/部）", ""]
        for r in detail:
            lines.append(f"### {r['book']}（{len(r['hits'])} 页 < {THRESHOLD} B）")
            for n, p in sorted(r["hits"])[:8]:
                lines.append(f"- {p.relative_to(SCAN_ROOTS[0])} — {n} B")
            lines.append("")

    (HUB / "gates.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if not quiet:
        flagged = [r for r in results if r["median"] < THRESHOLD]
        print(f"闸门：本地可测 {len(results)} 部 / {total_pages} 页，{total_hits} 页低于 {THRESHOLD} B，部级报警 {len(flagged)} 部")
        for r in sorted(flagged, key=lambda x: x["median"])[:10]:
            print(f"  - {r['book']}: 中位 {r['median']} B（{r['pages']} 页，最小 {r['min']}）")
        print(f"已写出：{(HUB / 'gates.txt').name}（只报不拦，退出码 0）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
