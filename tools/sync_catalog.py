#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_catalog.py — 道可道总站书目目录同步脚本

职责
----
扫描本地已在线的各书库，读取各库根级 ``VERSION`` / ``DESCRIPTION``，
解析远端仓库 slug 与最新 Release tag，生成总站根级 ``ALL-BOOKS.md``，
并刷新 ``README.md`` 中标记块内的书目表。

设计约束
--------
- 可重跑、幂等：重复执行产出一致；只覆盖生成物与标记块内内容。
- 不编造：缺 ``VERSION`` / ``DESCRIPTION`` 一律记 ``—``，并在报告里列出；
  缺远端或缺 tag 同样记 ``—``，不臆造版本号或链接。
- 失败即非零退出：目录缺失、读写异常等硬错误以非零码退出；
  元数据缺失属于「标记为 —」的可降级情形，不视为硬失败。

仅改动总站自身文件：``tools/sync_catalog.py``（本文件）、``ALL-BOOKS.md``、``README.md``。
不写各兄弟书库。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------- #
# 路径与常量
# --------------------------------------------------------------------------- #

HUB_ROOT = Path(__file__).resolve().parents[1]
SCAN_ROOT = Path(
    os.environ.get(
        "DAOKEDAO_SCAN_ROOT",
        "/home/user/Doubao/chats/38450693190946306",
    )
)
STAGED_ROOT = Path(
    os.environ.get(
        "DAOKEDAO_STAGED_ROOT",
        "/home/user/Doubao/staged",
    )
)

PAGES_BASE = "https://q1z2q3-debug.github.io"
REPO_BASE = "https://github.com/q1z2q3-debug"

ALL_BOOKS = HUB_ROOT / "ALL-BOOKS.md"
README = HUB_ROOT / "README.md"

MARK_START = "<!-- SYNC-CATALOG:START -->"
MARK_END = "<!-- SYNC-CATALOG:END -->"

# 在线库注册表：(本地目录名, 展示书名)
# 简介、版本、入口、tag 一律运行时实测，不在此手写版本号。
ONLINE_REPOS: list[tuple[str, str]] = [
    ("daokedao-jingang", "金刚经通释"),
    ("daokedao-liuzu", "六祖坛经 · 重校本"),
    ("daokedao-lunyu", "论语通释"),
    ("daokedao-sanzijing", "少儿启蒙国学读本 · 三字经"),
    ("daokedao-shangshu", "尚书通释"),
    ("daokedao-yijing", "易传通释"),
    ("runze-daodejing", "道德经心法读本"),
    ("润泽说-坛经", "坛经通释"),
    ("润泽说-心经", "心经通释"),
    ("润泽说-阴符经", "黄帝阴符经"),
    ("runze-daokedao", "道可道总站"),
]

# 待发布：仅本地暂存、尚未建远端的库。
PENDING_REPOS: list[tuple[Path, str]] = [
    (STAGED_ROOT / "daokedao-shiji", "史记通释"),
]

# 冷存库：只读不写、不进书目。在此登记仅为在报告中注明已排除。
EXCLUDED_COLD: list[str] = [
    "润泽说-少儿国学",
]

# --------------------------------------------------------------------------- #
# 数据结构
# --------------------------------------------------------------------------- #


@dataclass
class Book:
    title: str
    version: str = "—"
    description: str = "—"
    pages: str = "—"
    latest_tag: str = "—"
    status: str = "在线"
    repo_slug: str | None = None
    missing: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# 工具函数
# --------------------------------------------------------------------------- #

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?")


def read_text(path: Path) -> str | None:
    """读取单行文本，去首尾空白；文件不存在返回 None。"""
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8").strip() or None


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def remote_slug(repo: Path) -> str | None:
    """从 origin 远端 URL 解析仓库 slug；无远端返回 None。"""
    try:
        url = git("remote", "get-url", "origin", cwd=repo).strip()
    except subprocess.CalledProcessError:
        return None
    if not url:
        return None
    slug = url.rstrip("/").removesuffix(".git").split("/")[-1]
    return slug or None


def _semver_key(tag: str) -> tuple[int, int, int] | None:
    m = SEMVER_RE.match(tag.removeprefix("apk-").removeprefix("fig-orig-"))
    if not m:
        return None
    major, minor, patch = m.group(1), m.group(2), m.group(3) or "0"
    return (int(major), int(minor), int(patch))


def latest_release_tag(repo: Path, version: str) -> str:
    """取最新 Release tag：优先远端 ls-remote，失败回退本地 tag。

    候选为可解析语义版本的 tag；若存在与当前 VERSION 同版的 tag，优先取它。
    无候选返回 ``—``。
    """
    tags: list[str] = []
    try:
        out = git("ls-remote", "--tags", "origin", cwd=repo)
        tags = [line.split("/")[-1].strip() for line in out.splitlines() if "/tags/" in line]
    except (subprocess.CalledProcessError, Exception):
        try:
            tags = git("tag", "--list", cwd=repo).splitlines()
        except subprocess.CalledProcessError:
            tags = []

    candidates: list[tuple[tuple[int, int, int], str]] = []
    for tag in tags:
        key = _semver_key(tag)
        if key is not None:
            candidates.append((key, tag))
    if not candidates:
        return "—"

    # 与当前 VERSION 同版的 tag 优先；否则取语义版本最大者。
    if version and version != "—":
        want_plain = f"v{version}"
        want_apk = f"apk-v{version}"
        for _, tag in candidates:
            if tag in (want_plain, want_apk):
                return tag
    candidates.sort(key=lambda x: x[0])
    return candidates[-1][1]


def scan_repo(repo: Path, title: str, status: str) -> Book:
    book = Book(title=title, status=status)
    if not repo.exists():
        book.missing.append("目录缺失")
        return book

    version = read_text(repo / "VERSION")
    if version is None:
        book.missing.append("VERSION")
    else:
        book.version = version

    desc = read_text(repo / "DESCRIPTION")
    if desc is None:
        book.missing.append("DESCRIPTION")
    else:
        book.description = desc

    slug = remote_slug(repo)
    book.repo_slug = slug
    if slug:
        book.pages = f"{PAGES_BASE}/{slug}/"
    else:
        book.pages = "—"

    if status == "在线":
        book.latest_tag = latest_release_tag(repo, book.version)
    else:
        book.latest_tag = "—"

    return book


# --------------------------------------------------------------------------- #
# 渲染
# --------------------------------------------------------------------------- #


def md_link(label: str, url: str) -> str:
    if url == "—" or not url:
        return "—"
    return f"[{label}]({url})"


def render_table(books: list[Book]) -> str:
    lines = [
        "| 书名 | 版本 | 一句话简介 | Pages 入口 | Release 最新 tag |",
        "|---|---|---|---|---|",
    ]
    for b in books:
        pages = md_link("阅读站", b.pages) if b.pages != "—" else "—"
        tag = b.latest_tag
        if b.repo_slug and b.latest_tag != "—":
            tag = f"[{b.latest_tag}]({REPO_BASE}/{b.repo_slug}/releases/tag/{b.latest_tag})"
        lines.append(
            f"| {b.title} | {b.version} | {b.description} | {pages} | {tag} |"
        )
    return "\n".join(lines)


def build_all_books(online: list[Book], pending: list[Book]) -> str:
    now_note = "本文件由 `tools/sync_catalog.py` 实测生成，重跑即刷新；版本与简介取自各库根级 `VERSION`／`DESCRIPTION`，请勿手改表内数字。"
    parts = [
        "# 润泽说 道可道 · 全部书库",
        "",
        "作者：润泽（润泽博士）。  ",
        "许可：**CC BY-NC-SA 4.0**。署名、非商业、相同方式共享；构建代码 MIT（见 `LICENSE-CODE`）。",
        "",
        f"> {now_note}",
        "",
        "## 在线书库",
        "",
        render_table(online),
        "",
        "## 待发布",
        "",
        "下列库仅有本地暂存、**尚未推送远端**，暂不提供 Pages 入口与 Release tag；发布后重跑本脚本即自动补全。",
        "",
        render_table(pending),
        "",
    ]
    return "\n".join(parts)


def render_readme_block(online: list[Book], pending: list[Book]) -> str:
    lines = [
        MARK_START,
        "",
        "## 书目（脚本实测）",
        "",
        "下表由 `tools/sync_catalog.py` 扫描各库 `VERSION`／`DESCRIPTION` 生成，重跑即刷新；表内版本、简介、入口、tag 均为实测输出，不手写。完整书目与待发布条目见 [ALL-BOOKS.md](ALL-BOOKS.md)。",
        "",
        "### 在线书库",
        "",
        render_table(online),
        "",
        "### 待发布（未推送远端）",
        "",
        render_table(pending),
        "",
        MARK_END,
    ]
    return "\n".join(lines)


def update_readme(block: str) -> None:
    text = README.read_text(encoding="utf-8")
    if MARK_START in text and MARK_END in text:
        # 替换两个标记之间的内容（保留标记本身）。
        pattern = re.compile(
            re.escape(MARK_START) + r".*?" + re.escape(MARK_END),
            re.S,
        )
        new_text, n = pattern.subn(block, text, count=1)
        if n != 1:
            raise RuntimeError("README 标记块匹配异常")
    else:
        # 首次：在站点链接段落之后插入整块。
        anchor = "- 书目总表：[ALL-BOOKS.md](ALL-BOOKS.md)"
        if anchor not in text:
            raise RuntimeError("README 缺少书目锚点段落，无法插入标记块")
        new_text = text.replace(anchor, anchor + "\n\n" + block, 1)
    README.write_text(new_text, encoding="utf-8")


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #


def main() -> int:
    online: list[Book] = []
    missing_meta: list[str] = []

    for dirname, title in ONLINE_REPOS:
        repo = SCAN_ROOT / dirname
        book = scan_repo(repo, title, status="在线")
        online.append(book)
        for m in book.missing:
            missing_meta.append(f"{dirname} 缺 {m}")

    pending: list[Book] = []
    for repo, title in PENDING_REPOS:
        book = scan_repo(repo, title, status="待发布")
        pending.append(book)
        for m in book.missing:
            missing_meta.append(f"{repo.name}（待发布）缺 {m}")

    # 生成物
    ALL_BOOKS.write_text(build_all_books(online, pending), encoding="utf-8")
    update_readme(render_readme_block(online, pending))

    # 报告（stdout）
    print(f"扫描根目录：{SCAN_ROOT}")
    print(f"在线书库：{len(online)} 条；待发布：{len(pending)} 条；冷存排除：{len(EXCLUDED_COLD)} 条")
    print()
    print("书目明细：")
    for b in online + pending:
        print(f"  - {b.title} | {b.version} | {b.description} | {b.pages} | {b.latest_tag} | {b.status}")
    print()
    if missing_meta:
        print("元数据缺失（已记 —，未编造）：")
        for m in missing_meta:
            print(f"  ! {m}")
    else:
        print("元数据缺失：无")
    print()
    print("冷存库（只读不写、未进书目）：")
    for name in EXCLUDED_COLD:
        print(f"  - {name}")
    print()
    print(f"已写出：{ALL_BOOKS.relative_to(HUB_ROOT)}")
    print(f"已刷新：{README.relative_to(HUB_ROOT)} 标记块")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 — 硬错误统一非零退出
        print(f"[sync_catalog] 失败：{exc}", file=sys.stderr)
        sys.exit(1)
