# -*- coding: utf-8 -*-
"""按 build.py 的 APK 条目生成下载二维码（PNG，qrcode，600×600，border=4）。
SVG 版描边细、扫码器不稳，统一改 PNG。用法: python3 scripts/make_apk_qr.py [key...]"""
import os, re, sys
import qrcode

SITE = "https://q1z2q3-debug.github.io/runze-daokedao"
src = open('build.py', encoding='utf-8').read()
pat = re.compile(r'dict\(key="([a-z]+)", title="[^"]*", ver="[^"]*", size="[^"]*", file="([^"]+)"')
items = pat.findall(src)
# 二进制不入库时，总站 docs/apk 里没有该包：二维码改编码 Release 直链
dl_pat = re.compile(r'dict\(key="([a-z]+)".*?dl="([^"]+)"', re.S)
want = sys.argv[1:] or [k for k, _ in items]
for key, f in items:
    if key not in want:
        continue
    dl = dict(dl_pat.findall(src)).get(key, "")
    tracked = os.popen(f'git ls-files "docs/apk/{f}"').read().strip()
    url = f"{SITE}/apk/{f}" if tracked else (dl or f"{SITE}/apk/{f}")
    img = qrcode.make(url, box_size=10, border=4)
    img.save(f"docs/assets/apk-qr/{key}.png")
    print(key, url)
