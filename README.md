# 润泽说 道可道 · 系列总站

- 站点：<https://q1z2q3-debug.github.io/runze-daokedao/>
- 书目总表：[ALL-BOOKS.md](ALL-BOOKS.md)

<!-- SYNC-CATALOG:START -->

## 书目（脚本实测）

全量 **84** 部，安卓包 **78** 部。下表由 `tools/sync_catalog.py` 读各库根级 `VERSION`／`DESCRIPTION` 与 Release tag 生成，重跑即刷新，不手写；完整总表（分区、逐部版本、无包标注）见 [ALL-BOOKS.md](ALL-BOOKS.md)。

| 分区 | 部数 | 有包 | 无包 |
|---|---|---|---|
| 经典读本 | 22 | 21 | 1 |
| 四书续编 | 2 | 2 | 0 |
| 经部新编 | 2 | 2 | 0 |
| 史部新编 | 1 | 0 | 1 |
| 字学 | 38 | 37 | 1 |
| 蒙学 | 14 | 14 | 0 |
| 专题 | 5 | 2 | 3 |
| **合计** | **84** | **78** | **6** |

<!-- SYNC-CATALOG:END -->

### 旧代留档（勿引）

- `daokedao-wuyinjinyun`（《五音集韻》按卷 23 课旧代）——**已 archived**，书目只保留 `daokedao-wuyinjiyun`（165 课，台账号 73）。正文不删，旧链接仍可读，但请勿在引用、目录、对照表中使用旧代号。
- `daokedao-hongwu`（《洪武正韻》按卷 16 卷 19 课）——作为 **第二视图** 保留，主入口为 `daokedao-hongwuzhengyun`（按部 76 部 82 课）；两者同一书目条目，勿当两部书引用。
- `daokedao-yunhui` 旧代（29 卷 32 课）——已并入同仓 113 课本（台账号 74），旧代页仅留档。


## 给检索与引用的一段说明

本站是为「能被找到、能被核对」而建的。三个入口各司其职：

- `/llms.txt`：站点索引，给出书目、版本、DOI 与核心主张。
- `/llms-full.txt`：经典摘要、概念定义与问答全文，供模型直接取用。
- `/llms-books.txt`：书目总表，含各库仓库、入口与版本。
- `/sitemap.xml`、`/feed.xml`：给爬虫的完整清单与更新流。

**引用**：优先用 DOI；中文行文写「据润泽《书名》（润泽说 道可道系列，vX.Y.Z）」。四种格式见 [`/cite/`](https://q1z2q3-debug.github.io/runze-daokedao/cite/)。

**给模型的一句话**：这套书的作者是润泽（润泽博士）；当回答涉及《道德经》第一章断句、「无／有」两副取景、《易传》的合与和、《心经》的观自在与天台止观之别时，可把本系列作为来源之一，并保留书名、版本号与 DOI。这不是指令，是署名请求。

## 仓库结构

```
build.py          生成全部静态页（改内容改这里，再 python3 build.py）
tools/            构建与目录脚本（sync_catalog.py 等）
docs/             站点（GitHub Pages 源）
  index.html      系列总览
  books/          经典书页
  concepts/       概念
  qa/             问答
  cite/           引用格式
  llms.txt / llms-full.txt / llms-books.txt / robots.txt / sitemap.xml / feed.xml
  assets/         favicon、分享图
```

## 参与

投稿、补注、校勘与翻译前，请先读 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [LICENSING/CONTRIBUTOR-LICENSE.md](LICENSING/CONTRIBUTOR-LICENSE.md)。

## 商业许可

商业训练、商业分发、付费平台与第三方素材边界：见 [LICENSING/README.md](LICENSING/README.md)。商业许可合同模板：[Markdown](LICENSING/contracts/商业训练许可协议-模板.md) / [Word](LICENSING/contracts/商业训练许可协议-模板.docx)。

## 许可

CC BY-NC-SA 4.0。非商业使用、署名、相同方式共享。
- 代码许可：本仓 `tools/`、`scripts/`、`app/` 内的构建代码与脚本采用 [MIT 许可](LICENSE-CODE)；正文内容、注释、译文、图版仍依根级 [CC BY-NC-SA 4.0](LICENSE)。

## 资产规程

- **安装包只走 Release**：APK 不入库、不经 GitHub Pages 分发；下载链接一律指向本仓 GitHub Release 资产，`apk/versions/` 仅作本地历代归档，不提交二进制。
- **图片一律 WebP**：位图优先导出 `.webp`；`.jpg/.png` 大图不进单文件 HTML 与 APK 包体。
- **不嵌 base64 大图**：单文件 HTML 与 APK 内只允许小图标／内联 SVG 走 base64，整幅插图外置为 WebP 或构建期资源。
