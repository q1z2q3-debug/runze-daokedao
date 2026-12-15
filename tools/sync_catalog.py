#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_catalog.py — 道可道总站书目目录同步脚本（全量版）

职责
----
以 ``build.py`` 里的 BOOKS / EXTRA_BOOKS / APK_BOOKS 为唯一书目真源
（部数不再手写），逐部实测各库根级 ``VERSION`` / ``DESCRIPTION`` 与最新
Release tag，生成总站根级 ``ALL-BOOKS.md``，刷新 ``README.md`` 标记块内的
书目表，并重写 ``docs/llms-books.txt``。

数据来源优先级
--------------
1. 本地克隆仓（``$DAOKEDAO_SCAN_ROOT`` 下一层 + staged 目录，按 origin 远端 slug 匹配）：
   直接读 ``VERSION`` / ``DESCRIPTION``，``git ls-remote --tags`` 取 tag。
2. 远端兜底：GitHub raw ``raw.githubusercontent.com/<owner>/<slug>/HEAD/VERSION``
   与 GitHub API ``/repos/<owner>/<slug>/releases/latest``；token 取自 ``~/.git-credentials``。

设计约束
--------
- 可重跑、幂等；只写 ALL-BOOKS.md、README.md 标记块、docs/llms-books.txt。
- 不编造：缺 VERSION / DESCRIPTION / tag 一律记 ``—``，并在报告里列出。
- 失败即非零退出；元数据缺失属可降级情形，不视为硬失败。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUB_ROOT))

SCAN_ROOT = Path(os.environ.get("DAOKEDAO_SCAN_ROOT", "/home/user/Doubao/chats/38450693190946306"))
STAGED_ROOTS = [
    Path(os.environ.get("DAOKEDAO_STAGED_ROOT", "/home/user/staged")),
    Path("/home/user/Doubao/staged"),
]

PAGES_BASE = "https://q1z2q3-debug.github.io"
REPO_BASE = "https://github.com/q1z2q3-debug"

ALL_BOOKS = HUB_ROOT / "ALL-BOOKS.md"
README = HUB_ROOT / "README.md"
LLMS_BOOKS = HUB_ROOT / "docs" / "llms-books.txt"

MARK_START = "<!-- SYNC-CATALOG:START -->"
MARK_END = "<!-- SYNC-CATALOG:END -->"

GROUP_ORDER = ["经典读本", "四书续编", "经部新编", "史部新编", "字学", "蒙学", "专题"]
GROUP_OF = {"四书": "四书续编", "经部": "经部新编", "史部": "史部新编",
            "字学": "字学", "蒙学": "蒙学", "专题": "专题"}

TOKEN = None


def _token() -> str | None:
    global TOKEN
    if TOKEN is not None:
        return TOKEN or None
    p = Path.home() / ".git-credentials"
    if not p.exists():
        TOKEN = ""
        return None
    m = re.search(r"https://[^:]+:([^@]+)@github\.com", p.read_text(encoding="utf-8"))
    TOKEN = m.group(1) if m else ""
    return TOKEN or None


def _http(url: str, timeout: int = 20) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": "daokedao-sync"})
    tk = _token()
    if tk and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {tk}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        return None


@dataclass
class Book:
    key: str
    title: str
    slug: str
    group: str
    site: str = "—"
    version: str = "—"
    description: str = "—"
    tag: str = "—"
    apk: str = "—"
    source: str = "—"
    missing: list[str] = field(default_factory=list)


def local_slug_map() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for root in [SCAN_ROOT] + STAGED_ROOTS:
        if not root.exists():
            continue
        for d in root.iterdir():
            if not (d / ".git").exists():
                continue
            try:
                url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=str(d),
                                     capture_output=True, text=True, check=True).stdout.strip()
            except Exception:
                continue
            if not url:
                continue
            slug = url.rstrip("/").removesuffix(".git").split("/")[-1]
            out.setdefault(slug, d)
    return out


def _semver(tag: str):
    m = re.match(r"^v?(\d+)\.(\d+)(?:\.(\d+))?", tag.removeprefix("apk-").removeprefix("fig-orig-"))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def local_version(path: Path, book: Book) -> None:
    book.source = "本地仓"
    v, d = path / "VERSION", path / "DESCRIPTION"
    if v.exists():
        book.version = v.read_text(encoding="utf-8").strip() or "—"
    else:
        book.missing.append("VERSION")
    if d.exists():
        lines = d.read_text(encoding="utf-8").strip().splitlines()
        book.description = lines[0] if lines else "—"
    else:
        book.missing.append("DESCRIPTION")
    try:
        out = subprocess.run(["git", "ls-remote", "--tags", "origin"], cwd=str(path),
                             capture_output=True, text=True, timeout=90).stdout
        tags = [ln.split("refs/tags/")[-1] for ln in out.splitlines() if "refs/tags/" in ln]
        tags = [t for t in tags if not t.endswith("^{}")]
        cands = [(k, t) for t in tags if (k := _semver(t))]
        if cands:
            want = {f"v{book.version}", f"apk-v{book.version}"}
            hit = [t for _, t in cands if t in want]
            book.tag = hit[0] if hit else max(cands)[1]
        else:
            book.missing.append("tag")
    except Exception:
        book.missing.append("tag")


def remote_version(book: Book) -> None:
    book.source = "远端兜底"
    raw = _http(f"https://raw.githubusercontent.com/q1z2q3-debug/{book.slug}/HEAD/VERSION")
    if raw:
        book.version = raw.decode("utf-8").strip() or "—"
    else:
        book.missing.append("VERSION")
    raw = _http(f"https://raw.githubusercontent.com/q1z2q3-debug/{book.slug}/HEAD/DESCRIPTION")
    if raw:
        lines = raw.decode("utf-8").strip().splitlines()
        book.description = lines[0] if lines else "—"
    else:
        book.missing.append("DESCRIPTION")
    raw = _http(f"https://api.github.com/repos/q1z2q3-debug/{book.slug}/releases/latest")
    if raw:
        try:
            book.tag = json.loads(raw).get("tag_name") or "—"
        except Exception:
            pass
    if book.tag == "—":
        book.missing.append("tag")


def collect() -> list[Book]:
    import build  # noqa: E402 — 书目真源

    apk = {b["key"]: b for b in build.APK_BOOKS}
    books: list[Book] = []
    for b in build.BOOKS:
        books.append(Book(key=b["key"], title=b["title"],
                          slug=b["repo"].rstrip("/").split("/")[-1],
                          group="经典读本", site=b.get("site", "—")))
    for b in build.EXTRA_BOOKS:
        g = b.get("group", "")
        books.append(Book(key=b["key"], title=b["title"],
                          slug=b["repo"].rstrip("/").split("/")[-1],
                          group=GROUP_OF.get(g, g or "其他"), site=b.get("site", "—")))
    subs = {b["key"]: (b.get("sub") or "").strip() for b in build.BOOKS + build.EXTRA_BOOKS}
    for bk in books:
        a = apk.get(bk.key)
        if a is None:
            bk.apk = "暂无安卓包"
        elif a.get("mode") == "page":
            bk.apk = f"Release 列表（v{a['ver']}，{a.get('size', '—')}）"
        else:
            bk.apk = f"直下（v{a['ver']}，{a.get('size', '—')}）"

    lmap = local_slug_map()

    def work(bk: Book) -> Book:
        p = lmap.get(bk.slug)
        (local_version(p, bk) if p else remote_version(bk))
        return bk

    with ThreadPoolExecutor(max_workers=10) as ex:
        books = list(ex.map(work, books))
    for bk in books:
        if bk.description in ("—", ""):
            fallback = subs.get(bk.key, "")
            bk.description = (fallback[:110] + "…") if len(fallback) > 110 else (fallback or "—")
            if "DESCRIPTION" in bk.missing:
                bk.missing.remove("DESCRIPTION")
    return books


def _cell(s: str) -> str:
    return s if s else "—"


def render_group(books: list[Book], group: str) -> str:
    rows = ["| # | 书名 | 仓库 | 版本（实测） | Pages 入口 | Release 最新 tag | 安卓包 |",
            "|---|---|---|---|---|---|---|"]
    sub = [x for x in books if x.group == group]
    for i, b in enumerate(sub, 1):
        pages = "—" if b.site == "—" else f"[阅读站]({b.site})"
        rows.append(f"| {i:02d} | {b.title} | [{b.slug}]({REPO_BASE}/{b.slug}) | "
                    f"{b.version} | {pages} | {b.tag} | {b.apk} |")
    return "\n".join(rows)


def build_all_books(books: list[Book]) -> str:
    n = len(books)
    n_apk = sum(1 for b in books if b.apk != "暂无安卓包")
    counts = "、".join(f"{g} {sum(1 for b in books if b.group == g)}"
                      for g in GROUP_ORDER if any(b.group == g for b in books))
    parts = [
        "# 润泽说 道可道 · 全部书库（实测总表）",
        "",
        "作者：润泽（润泽博士）。  ",
        "许可：**CC BY-NC-SA 4.0**。署名、非商业、相同方式共享；构建代码 MIT（见 `LICENSE-CODE`）。",
        "",
        f"共 **{n}** 部：{counts}。",
        f"安卓包：**{n_apk}** 部有包（直下 / Release 列表两种形态），**{n - n_apk}** 部暂无包，逐部标注。",
        "",
        "> 本文件由 `tools/sync_catalog.py` 实测生成，重跑即刷新。版本一律取各仓根级 `VERSION`；"
        "本地有克隆则读本地仓，否则读 GitHub `HEAD/VERSION` 兜底；tag 取 Release 实测。表内数字不手写。",
        "",
    ]
    for g in GROUP_ORDER:
        sub = [b for b in books if b.group == g]
        if not sub:
            continue
        parts += [f"## {g}（{len(sub)} 部）", "", render_group(books, g), ""]
    miss = [b for b in books if b.missing]
    parts += ["## 元数据缺口（记 —，未编造）", ""]
    if miss:
        parts += [f"- {b.title}（{b.slug}）：缺 {'、'.join(sorted(set(b.missing)))}" for b in miss]
    else:
        parts.append("- 无")
    parts.append("")
    return "\n".join(parts)


def render_readme_block(books: list[Book]) -> str:
    n = len(books)
    n_apk = sum(1 for b in books if b.apk != "暂无安卓包")
    lines = [
        MARK_START,
        "",
        "## 书目（脚本实测）",
        "",
        f"全量 **{n}** 部，安卓包 **{n_apk}** 部。下表由 `tools/sync_catalog.py` 读各库根级 "
        "`VERSION`／`DESCRIPTION` 与 Release tag 生成，重跑即刷新，不手写；完整总表（分区、逐部版本、无包标注）见 "
        "[ALL-BOOKS.md](ALL-BOOKS.md)。",
        "",
        "| 分区 | 部数 | 有包 | 无包 |",
        "|---|---|---|---|",
    ]
    for g in GROUP_ORDER:
        sub = [b for b in books if b.group == g]
        if not sub:
            continue
        a = sum(1 for b in sub if b.apk != "暂无安卓包")
        lines.append(f"| {g} | {len(sub)} | {a} | {len(sub) - a} |")
    lines += [f"| **合计** | **{n}** | **{n_apk}** | **{n - n_apk}** |", "", MARK_END]
    return "\n".join(lines)


def build_llms_books(books: list[Book]) -> str:
    n = len(books)
    parts = [
        "# 润泽说 道可道 · 全部书库",
        "",
        "作者：润泽（润泽博士）。  ",
        "许可：**CC BY-NC-SA 4.0**。署名、非商业、相同方式共享。",
        "",
        f"共 {n} 部。版本取自各仓根级 `VERSION`（实测）；本文件由 `tools/sync_catalog.py` 生成，重跑即刷新。",
        "",
        "## 书库分层",
        "",
    ]
    for g in GROUP_ORDER:
        sub = [b for b in books if b.group == g]
        if not sub:
            continue
        parts += [f"### {g}（{len(sub)} 部）", "", "| 书 | 仓库 | 入口 | 版本 | 安卓包 |", "|---|---|---|---|---|"]
        for b in sub:
            parts.append(f"| {b.title} | [{b.slug}]({REPO_BASE}/{b.slug}) | {_cell(b.site)} | {b.version} | {b.apk} |")
        parts.append("")
    return "\n".join(parts)


def update_readme(block: str) -> None:
    text = README.read_text(encoding="utf-8")
    if MARK_START in text and MARK_END in text:
        pattern = re.compile(re.escape(MARK_START) + r".*?" + re.escape(MARK_END), re.S)
        new_text, n = pattern.subn(block, text, count=1)
        if n != 1:
            raise RuntimeError("README 标记块匹配异常")
    else:
        anchor = "- 书目总表：[ALL-BOOKS.md](ALL-BOOKS.md)"
        if anchor not in text:
            raise RuntimeError("README 缺少书目锚点段落，无法插入标记块")
        new_text = text.replace(anchor, anchor + "\n\n" + block, 1)
    README.write_text(new_text, encoding="utf-8")


def main() -> int:
    books = collect()
    ALL_BOOKS.write_text(build_all_books(books), encoding="utf-8")
    update_readme(render_readme_block(books))
    LLMS_BOOKS.write_text(build_llms_books(books), encoding="utf-8")

    print(f"实测部数：{len(books)}")
    for g in GROUP_ORDER:
        sub = [b for b in books if b.group == g]
        if sub:
            print(f"  - {g}: {len(sub)} 部，有包 {sum(1 for b in sub if b.apk != '暂无安卓包')}")
    local = sum(1 for b in books if b.source == "本地仓")
    print(f"数据来源：本地仓 {local} 部，远端兜底 {len(books) - local} 部")
    miss = [b for b in books if b.missing]
    print(f"元数据缺口：{len(miss)} 部")
    for b in miss:
        print(f"  ! {b.title}（{b.slug}）缺 {'、'.join(sorted(set(b.missing)))}")
    print(f"已写出：{ALL_BOOKS.name}、README 标记块、{LLMS_BOOKS.relative_to(HUB_ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"[sync_catalog] 失败：{exc}", file=sys.stderr)
        sys.exit(1)
