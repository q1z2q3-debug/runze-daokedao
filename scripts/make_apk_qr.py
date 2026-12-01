# -*- coding: utf-8 -*-
"""按 build.py 的 APK 条目生成下载二维码（PNG，qrcode，600×600，border=4）。
PNG 用 qrcode；SVG 用 segno（error=h，矢量可解码，供网页嵌用）。用法: python3 scripts/make_apk_qr.py [key...]"""
import re, sys
import qrcode
import segno

SITE = "https://q1z2q3-debug.github.io/runze-daokedao"
src = open('build.py', encoding='utf-8').read()
pat = re.compile(r'dict\(key="([a-z]+)", title="[^"]*", ver="[^"]*", size="[^"]*", file="([^"]+)"')
items = pat.findall(src)
want = sys.argv[1:] or [k for k, _ in items]
for key, f in items:
    if key not in want:
        continue
    url = f"{SITE}/apk/{f}"
    img = qrcode.make(url, box_size=10, border=4)
    img.save(f"docs/assets/apk-qr/{key}.png")
    segno.make(url, error="h").save(f"docs/assets/apk-qr/{key}.svg",
                                    scale=10, border=4, dark="black", light="white")
    print(key, url)
